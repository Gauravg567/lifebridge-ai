"""Resilience, emergency 112 availability, and manual fallback tests."""

from __future__ import annotations

import json
import re

import pytest
from google.genai import errors as genai_errors

from tests.conftest import build_test_app, make_fake_response


def test_emergency_112_accessible_before_any_input(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    app, _ = build_test_app(lambda **_kw: None)
    client = app.test_client()

    resp = client.get("/")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert 'href="tel:112"' in html
    assert "National Emergency Helpline" in html
    assert "Copy Number (112)" in html

    # Preloaded bootstrap JSON supports offline resilience
    match = re.search(
        r'<script id="lifebridge-bootstrap" type="application/json">(.*?)</script>',
        html,
        re.DOTALL,
    )
    assert match is not None
    bootstrap = json.loads(match.group(1))
    assert bootstrap["emergency_contacts"][0]["phone_number"] == "112"
    assert bootstrap["emergency_contacts"][0]["tel_uri"] == "tel:112"
    assert "flood" in bootstrap["fallback_actions"]


def test_manual_fallback_works_without_api_key_or_gemini_calls(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    app, fake_client = build_test_app(lambda **_kw: None)
    client = app.test_client()

    resp = client.post(
        "/api/v1/fallback",
        json={"category": "fire", "confirmed_conditions": ["smoke_present"]},
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["request_status"] == "manual_fallback"
    assert data["analysis_mode"] == "manual_fallback"
    assert data["ai_analyzed"] is False
    assert data["incident_verification_status"] == "Source-supported"
    assert data["emergency_contacts"][0]["tel_uri"] == "tel:112"
    assert any(a["action_id"] == "act_fire_crawl_smoke" for a in data["approved_actions"])
    assert len(fake_client.models.calls) == 0


def test_manual_fallback_ambiguous_natural_disaster_withholds_subtype_actions(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    app, _ = build_test_app(lambda **_kw: None)
    client = app.test_client()

    resp = client.post("/api/v1/fallback", json={"category": "natural_disaster"})
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["incident_verification_status"] == "Needs confirmation"
    assert len(data["approved_actions"]) == 1
    assert data["approved_actions"][0]["action_id"] == "act_call_112_natural_disaster"
    assert len(data["verification_results"]["withheld_actions"]) >= 3


def test_gemini_outage_degrades_gracefully_and_preserves_112_and_safety_screen(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")

    def handler(**_kw):
        raise genai_errors.ServerError(503, {"error": {"message": "Backend outage"}})

    app, fake_client = build_test_app(handler)
    client = app.test_client()

    resp = client.post(
        "/api/v1/analyze",
        json={
            "input_type": "text",
            "content": "I am fine, but the water is rising and I cannot open the door.",
            "country": "IN",
        },
    )
    assert resp.status_code == 503
    data = resp.get_json()
    assert data["request_status"] == "degraded_ai_unavailable"
    assert data["ai_analyzed"] is False
    assert data["manual_fallback_available"] is True
    assert data["emergency_contacts"][0]["tel_uri"] == "tel:112"
    assert data["safety_screen_alert"]["immediate_danger_suspected"] is True
    assert data["safety_screen_alert"]["minimization_contradiction_detected"] is True
    # Bounded retries: 1 initial + 1 transient retry = 2
    assert len(fake_client.models.calls) == 2


def test_recovery_after_transient_gemini_outage(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    call_num = 0

    def handler(**_kw):
        nonlocal call_num
        call_num += 1
        if call_num <= 2:
            raise genai_errors.ServerError(503, {"error": {"message": "Temporary outage"}})
        return make_fake_response(
            {
                "category": "fire",
                "subcategory": "structural_fire",
                "additional_categories": [],
                "urgency": "critical",
                "summary": "Smoke reported on staircase.",
                "facts": [{"name": "hazard", "value": "smoke", "evidence": "Smoke on staircase"}],
                "danger_indicators": [
                    {"indicator": "smoke", "severity": "critical", "evidence": "Smoke on staircase"}
                ],
                "contradictions": [],
                "missing_information": ["exact floor"],
                "uncertain_information": [],
                "location_mentioned": None,
                "location_scope": "none",
                "time_mentioned": None,
                "people_affected": None,
                "vulnerable_individuals": [],
                "temporality": "current",
                "immediate_danger": True,
                "detected_language": "en",
                "out_of_vertical_scope": False,
            }
        )

    app, _ = build_test_app(handler)
    client = app.test_client()

    first = client.post("/api/v1/analyze", json={"content": "Smoke on staircase"})
    assert first.status_code == 503

    second = client.post("/api/v1/analyze", json={"content": "Smoke on staircase"})
    assert second.status_code == 200
    body = second.get_json()
    assert body["request_status"] == "ok"
    assert body["ai_analyzed"] is True
    assert body["category"] == "fire"
