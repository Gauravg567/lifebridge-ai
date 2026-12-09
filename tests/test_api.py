"""Integration and API contract tests via Flask test client."""

from __future__ import annotations

import pytest

from tests.conftest import build_test_app, make_fake_response


def test_health_and_domains_endpoints(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    app, fake_client = build_test_app(lambda **_kw: None)
    client = app.test_client()

    health = client.get("/health")
    assert health.status_code == 200
    assert health.get_json()["status"] == "ok"
    assert len(fake_client.models.calls) == 0

    domains = client.get("/api/v1/domains")
    assert domains.status_code == 200
    data = domains.get_json()
    assert data["vertical"]["is_provisional"] is True
    assert "Pan-India" in data["geographic_scope"]
    assert len(data["categories"]) == 7
    assert data["emergency_contacts"][0]["phone_number"] == "112"


def test_accessibility_structure_of_index_html(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    app, _ = build_test_app(lambda **_kw: None)
    client = app.test_client()

    html = client.get("/").get_data(as_text=True)
    assert '<html lang="en">' in html
    assert 'class="skip-link"' in html
    assert '<main id="main-content"' in html
    assert html.count("<h1") == 1
    assert 'for="situation-input"' in html
    assert 'for="location-input"' in html
    assert 'for="language-select"' in html
    assert 'for="fallback-category-select"' in html
    assert 'aria-live="polite"' in html


def test_analyze_api_contract_end_to_end(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")

    def handler(**_kw):
        return make_fake_response(
            {
                "category": "road_accident",
                "subcategory": "highway",
                "additional_categories": [],
                "urgency": "high",
                "summary": "Vehicle collision reported on highway with injured driver.",
                "facts": [
                    {"name": "incident", "value": "vehicle collision", "evidence": "gaadi takra gayi hai"},
                    {"name": "injury", "value": "driver injured", "evidence": "driver ko chot lagi hai"},
                ],
                "danger_indicators": [
                    {"indicator": "active highway traffic", "severity": "high", "evidence": "traffic tez chal raha hai"}
                ],
                "contradictions": [],
                "missing_information": ["exact highway milestone"],
                "uncertain_information": [],
                "location_mentioned": None,
                "location_scope": "none",
                "time_mentioned": "current",
                "people_affected": "1+",
                "vulnerable_individuals": [],
                "temporality": "current",
                "immediate_danger": True,
                "detected_language": "hinglish",
                "out_of_vertical_scope": False,
            }
        )

    app, fake_client = build_test_app(handler)
    client = app.test_client()

    resp = client.post(
        "/api/v1/analyze",
        json={
            "input_type": "text",
            "content": "Highway par gaadi takra gayi hai, driver ko chot lagi hai aur traffic tez chal raha hai.",
            "language": "auto",
            "country": "IN",
        },
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["schema_version"] == "1.0.0"
    assert data["request_status"] == "ok"
    assert data["ai_analyzed"] is True
    assert data["category"] == "road_accident"
    assert data["detected_language"] == "hinglish"
    assert data["incident_verification_status"] == "Source-supported"
    assert len(data["approved_actions"]) >= 2
    assert all(url.startswith("https://") for url in data["source_urls"])
    assert len(fake_client.models.calls) == 1


def test_rate_limiting_returns_429_with_retry_after(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    app, _ = build_test_app(lambda **_kw: None, rate_limit_max=2)
    client = app.test_client()

    assert client.post("/api/v1/fallback", json={"category": "flood"}).status_code == 200
    assert client.post("/api/v1/fallback", json={"category": "fire"}).status_code == 200
    limited = client.post("/api/v1/fallback", json={"category": "flood"})
    assert limited.status_code == 429
    assert "Retry-After" in limited.headers
    assert limited.get_json()["emergency_contacts"][0]["phone_number"] == "112"


def test_404_and_405_error_handlers(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    app, _ = build_test_app(lambda **_kw: None)
    client = app.test_client()

    not_found = client.get("/api/v1/nonexistent")
    assert not_found.status_code == 404
    assert not_found.get_json()["error"]["code"] == "NOT_FOUND"

    method_err = client.get("/api/v1/analyze")
    assert method_err.status_code == 405
    assert method_err.get_json()["error"]["code"] == "METHOD_NOT_ALLOWED"


def test_invalid_fallback_category_returns_400(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    app, _ = build_test_app(lambda **_kw: None)
    client = app.test_client()

    resp = client.post("/api/v1/fallback", json={"category": "alien_invasion"})
    assert resp.status_code == 400
    assert resp.get_json()["error"]["code"] == "UNKNOWN_CATEGORY"
