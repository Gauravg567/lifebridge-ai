"""Tests for GeminiService structured extraction and all outage/failure edge cases."""

from __future__ import annotations

import os

import pytest
from google.genai import errors as genai_errors

from config import AppConfig
from services.gemini_service import GeminiService, GeminiServiceError
from tests.conftest import FakeGeminiClient, make_fake_response


def test_missing_api_key_fails_safely_without_network(
    monkeypatch: pytest.MonkeyPatch,
    app_config: AppConfig,
) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    called = False

    def factory(_key: str, _timeout: int):
        nonlocal called
        called = True
        return FakeGeminiClient(lambda **_kw: None)

    svc = GeminiService(app_config, client_factory=factory)
    with pytest.raises(GeminiServiceError) as exc:
        svc.extract_incident("Water is rising")
    assert exc.value.code == "GEMINI_MISSING_KEY"
    assert exc.value.http_status == 503
    assert called is False


def test_gemini_503_retries_bounded_then_degrades(
    monkeypatch: pytest.MonkeyPatch,
    app_config: AppConfig,
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "test-key-not-real")
    attempts = 0

    def handler(**_kw):
        nonlocal attempts
        attempts += 1
        raise genai_errors.ServerError(503, {"error": {"message": "Service unavailable"}})

    svc = GeminiService(app_config, client_factory=lambda _k, _t: FakeGeminiClient(handler))
    with pytest.raises(GeminiServiceError) as exc:
        svc.extract_incident("Fire on 2nd floor")
    assert exc.value.code == "GEMINI_UPSTREAM_UNAVAILABLE"
    assert exc.value.http_status == 503
    assert attempts == 1 + app_config.gemini_max_transient_retries


def test_gemini_429_does_not_retry(
    monkeypatch: pytest.MonkeyPatch,
    app_config: AppConfig,
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "test-key-not-real")
    attempts = 0

    def handler(**_kw):
        nonlocal attempts
        attempts += 1
        raise genai_errors.ClientError(429, {"error": {"message": "Quota exceeded"}})

    svc = GeminiService(app_config, client_factory=lambda _k, _t: FakeGeminiClient(handler))
    with pytest.raises(GeminiServiceError) as exc:
        svc.extract_incident("Fire on 2nd floor")
    assert exc.value.code == "GEMINI_QUOTA_EXCEEDED"
    assert exc.value.http_status == 429
    assert attempts == 1


def test_gemini_invalid_credentials_401_does_not_retry(
    monkeypatch: pytest.MonkeyPatch,
    app_config: AppConfig,
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "invalid-key")
    attempts = 0

    def handler(**_kw):
        nonlocal attempts
        attempts += 1
        raise genai_errors.ClientError(401, {"error": {"message": "API key invalid"}})

    svc = GeminiService(app_config, client_factory=lambda _k, _t: FakeGeminiClient(handler))
    with pytest.raises(GeminiServiceError) as exc:
        svc.extract_incident("Flood water rising")
    assert exc.value.code == "GEMINI_AUTH_ERROR"
    assert exc.value.http_status == 503
    assert attempts == 1
    # Never expose internal provider message
    assert "API key invalid" not in exc.value.user_message


def test_gemini_timeout_retries_bounded_and_returns_504(
    monkeypatch: pytest.MonkeyPatch,
    app_config: AppConfig,
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    attempts = 0

    def handler(**_kw):
        nonlocal attempts
        attempts += 1
        raise TimeoutError("Read timed out")

    svc = GeminiService(app_config, client_factory=lambda _k, _t: FakeGeminiClient(handler))
    with pytest.raises(GeminiServiceError) as exc:
        svc.extract_incident("Earthquake shaking")
    assert exc.value.code == "GEMINI_TIMEOUT"
    assert exc.value.http_status == 504
    assert attempts == 1 + app_config.gemini_max_transient_retries


def test_gemini_malformed_json_rejected(
    monkeypatch: pytest.MonkeyPatch,
    app_config: AppConfig,
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    svc = GeminiService(
        app_config,
        client_factory=lambda _k, _t: FakeGeminiClient(
            lambda **_kw: make_fake_response("{not valid json")
        ),
    )
    with pytest.raises(GeminiServiceError) as exc:
        svc.extract_incident("Gas leak in kitchen")
    assert exc.value.code == "GEMINI_MALFORMED_JSON"


def test_gemini_empty_response_rejected(
    monkeypatch: pytest.MonkeyPatch,
    app_config: AppConfig,
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    svc = GeminiService(
        app_config,
        client_factory=lambda _k, _t: FakeGeminiClient(
            lambda **_kw: make_fake_response("   ")
        ),
    )
    with pytest.raises(GeminiServiceError) as exc:
        svc.extract_incident("Road accident")
    assert exc.value.code == "GEMINI_EMPTY_RESPONSE"


def test_gemini_schema_validation_failure_rejected(
    monkeypatch: pytest.MonkeyPatch,
    app_config: AppConfig,
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    svc = GeminiService(
        app_config,
        client_factory=lambda _k, _t: FakeGeminiClient(
            lambda **_kw: make_fake_response({"category": "flood", "urgency": "super_duper"})
        ),
    )
    with pytest.raises(GeminiServiceError) as exc:
        svc.extract_incident("Flooding")
    assert exc.value.code == "GEMINI_SCHEMA_INVALID"


def test_gemini_safety_filter_block_handled(
    monkeypatch: pytest.MonkeyPatch,
    app_config: AppConfig,
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    svc = GeminiService(
        app_config,
        client_factory=lambda _k, _t: FakeGeminiClient(
            lambda **_kw: make_fake_response("", finish_reason="SAFETY")
        ),
    )
    with pytest.raises(GeminiServiceError) as exc:
        svc.extract_incident("Dangerous incident")
    assert exc.value.code == "GEMINI_SAFETY_BLOCKED"


def test_gemini_network_error_mid_processing_handled(
    monkeypatch: pytest.MonkeyPatch,
    app_config: AppConfig,
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")

    def handler(**_kw):
        raise OSError("Connection reset by peer")

    svc = GeminiService(app_config, client_factory=lambda _k, _t: FakeGeminiClient(handler))
    with pytest.raises(GeminiServiceError) as exc:
        svc.extract_incident("Smoke in building")
    assert exc.value.code == "GEMINI_NETWORK_ERROR"


def test_gemini_valid_structured_extraction_and_delimiters(
    monkeypatch: pytest.MonkeyPatch,
    app_config: AppConfig,
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    valid_payload = {
        "category": "flood",
        "subcategory": "flash_flood",
        "additional_categories": ["trapped_structural"],
        "urgency": "critical",
        "summary": "User reports rising water and jammed door despite stating they are fine.",
        "facts": [
            {"name": "hazard", "value": "rising water", "evidence": "water is rising"},
        ],
        "danger_indicators": [
            {"indicator": "trapped indoors", "severity": "critical", "evidence": "cannot open the door"},
        ],
        "contradictions": [
            {
                "description": "User claims to be fine while trapped by rising floodwater.",
                "user_reassurance": "I am fine",
                "conflicting_danger": "water is rising",
                "evidence": "I am fine, but the water is rising",
            }
        ],
        "missing_information": ["city or district"],
        "uncertain_information": [],
        "location_mentioned": None,
        "location_scope": "none",
        "time_mentioned": None,
        "people_affected": "1+",
        "vulnerable_individuals": [],
        "temporality": "current",
        "immediate_danger": True,
        "detected_language": "en",
        "out_of_vertical_scope": False,
    }
    fake_client = FakeGeminiClient(lambda **_kw: make_fake_response(valid_payload))
    svc = GeminiService(app_config, client_factory=lambda _k, _t: fake_client)
    res = svc.extract_incident("I am fine, but the water is rising and I cannot open the door.")
    assert res.category == "flood"
    assert res.immediate_danger is True
    assert len(fake_client.models.calls) == 1
    assert "<UNTRUSTED_USER_REPORT>" in str(fake_client.models.calls[0]["contents"])


@pytest.mark.skipif(
    not os.environ.get("GEMINI_API_KEY"),
    reason="Live Gemini integration test requires GEMINI_API_KEY in environment.",
)
def test_live_gemini_integration_optional() -> None:
    """Real end-to-end Gemini API extraction test (skipped unless GEMINI_API_KEY is set)."""
    cfg = AppConfig.from_env()
    svc = GeminiService(cfg)
    result = svc.extract_incident(
        "I am fine, no big deal, just water is rising in my room and the door is jammed.",
        language="en",
    )
    assert result.category in {"flood", "trapped_structural"}
    assert result.immediate_danger is True
    assert result.urgency in {"critical", "high"}
    assert len(result.contradictions) >= 1
