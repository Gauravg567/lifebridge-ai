"""Behavior-preserving performance and resource lifecycle regressions."""
from pathlib import Path
from unittest.mock import Mock

import pytest
from pydantic import BaseModel

from schemas import ActionRecord, SourceRecord
from services.ai_resources import managed_client, schema_for
from services.evidence import EvidenceMatcher
from services.knowledge_service import KnowledgeBase


@pytest.mark.parametrize(("report", "quote", "expected"), [
    ("Water is rising!", "water is rising", True),
    ("Water, is rising", "Water is rising", True),
    ("पानी बढ़ रहा है", "पानी बढ़ रहा है", True),
    ("Nobody is injured", "three people are injured", False),
    ("a", "a", False),
    ("Water is rising", "", False),
    ("The door is jammed.  Help!", "door is jammed", True),
])
def test_prepared_evidence(report, quote, expected):
    assert EvidenceMatcher(report).matches(quote) is expected


def test_number_sanitization_and_request_isolation():
    first = EvidenceMatcher("Water rising. My reference is 1234567890.")
    second = EvidenceMatcher("Fire reported")
    assert first.sanitize("Call 112", {"112"}) == "Call 112"
    assert first.sanitize("1234567890", {"112"}) == "1234567890"
    assert second.sanitize("1234567890", {"112"}) == "[unverified-number-removed]"
    assert not second.matches("Water rising")


def test_schema_copy_isolated():
    class Example(BaseModel):
        value: str

    first = schema_for(Example)
    first["properties"]["value"]["type"] = "number"
    assert schema_for(Example)["properties"]["value"]["type"] == "string"


def test_client_closed_on_success_and_error():
    client = Mock()
    with managed_client(client) as same:
        assert same is client
    client.close.assert_called_once()
    client.reset_mock()
    with pytest.raises(RuntimeError, match="original"), managed_client(client):
        raise RuntimeError("original")
    client.close.assert_called_once()


def test_cleanup_failure_preserves_original_error():
    client = Mock()
    client.close.side_effect = OSError("cleanup failure")
    with pytest.raises(ValueError, match="original"), managed_client(client):
        raise ValueError("original")


def test_candidate_index_preserves_order_deduplication_and_country_filter():
    def action(action_id, category, country="IN", active=True):
        return ActionRecord(action_id=action_id, category=category, country=country, active=active,
                            title="Test action", instructions="Test instruction only", supporting_source_ids=["src"])

    actions = (action("aa", "fire"), action("bb", "flood"), action("cc", "fire"),
               action("dd", "fire", "US"), action("ee", "fire", active=False), action("aa", "flood"))
    kb = KnowledgeBase({}, (), {}, {}, actions, ())
    assert [x.action_id for x in kb.get_candidate_actions(["flood", "fire", "flood"])] == ["bb", "aa", "cc"]
    assert [x.action_id for x in kb.get_candidate_actions(["fire"], "us")] == ["dd"]


def test_production_assets_match_local_and_logic_loads_first():
    root = Path(__file__).resolve().parents[1]
    for name in ("js/script.js", "js/incident_logic.js", "css/style.css"):
        assert (root / "static" / name).read_bytes() == (root / "public/static" / name).read_bytes()
    template = (root / "templates/index.html").read_text(encoding="utf-8")
    assert template.index("js/incident_logic.js") < template.index("js/script.js")
    assert template.index('id="media-result-observations"') < template.index('id="media-evidence-details"')


@pytest.mark.parametrize(("overrides", "expected"), [
    ({}, True),
    ({"active": False}, False),
    ({"review_status": "unreviewed"}, False),
    ({"country": "US"}, False),
    ({"supported_action_ids": ["other"]}, False),
    ({"review_expires_at": "2000-01-01"}, False),
    ({"review_expires_at": "2099-02-31"}, False),
])
def test_indexed_fallback_preserves_source_safety(overrides, expected):
    action = ActionRecord(action_id="aa", category="flood", title="Test action",
                          instructions="Test instruction only", supporting_source_ids=["src"])
    data = {
        "source_id": "src",
        "organization_name": "Test organization",
        "title": "Test source",
        "url": "https://example.org",
        "reviewed_guidance": "Test source guidance",
        "geographical_region": "India",
        "country": "IN",
        "supported_action_ids": ["aa"],
        "review_date": "2020-01-01",
        "review_expires_at": "2099-01-01",
    }
    data.update(overrides)
    source = SourceRecord.model_validate(data)
    kb = KnowledgeBase({}, ({"category_id": "flood"},), {}, {"src": source}, (action,), ())
    assert bool(kb.build_fallback_preview("in")["flood"]) is expected
