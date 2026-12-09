"""Tests for the 14-stage deterministic verification engine and KB rules."""

from __future__ import annotations

import datetime as dt

from schemas import (
    DangerIndicator,
    ExtractedFact,
    GeminiIncidentExtraction,
)
from services.domain_router import route_incident
from services.knowledge_service import KnowledgeBase
from services.safety_screen import run_safety_screen
from services.verifier import verify_incident


def _make_extraction(**overrides) -> GeminiIncidentExtraction:
    defaults = {
        "category": "flood",
        "subcategory": "flash_flood",
        "additional_categories": [],
        "urgency": "critical",
        "summary": "Water rising outside house and door jammed.",
        "facts": [
            ExtractedFact(name="hazard", value="rising water", evidence="water is rising"),
        ],
        "danger_indicators": [
            DangerIndicator(
                indicator="entrapment",
                severity="critical",
                evidence="cannot open the door",
            )
        ],
        "contradictions": [],
        "missing_information": [],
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
    defaults.update(overrides)
    return GeminiIncidentExtraction(**defaults)


def test_source_supported_when_evidence_matches_and_sources_valid(kb: KnowledgeBase) -> None:
    text = "I am fine, but the water is rising outside my house and I cannot open the door."
    screen = run_safety_screen(text)
    extraction = _make_extraction(
        additional_categories=["trapped_structural"],
        urgency="low",
        immediate_danger=False,
    )
    route = route_incident(
        kb,
        extraction.category,
        extraction.subcategory,
        extraction.additional_categories,
        screen.matched_categories,
        extraction.out_of_vertical_scope,
    )
    res = verify_incident(
        kb=kb,
        route=route,
        safety_screen=screen,
        raw_input=text,
        extraction=extraction,
        today=dt.date(2026, 12, 9),
    )
    # Deterministic verifier must catch contradiction & escalate urgency from Gemini's 'low'
    assert res.urgency == "critical"
    assert res.immediate_danger is True
    assert len(res.verified_contradictions) >= 1
    assert res.report.overall_status == "Source-supported"
    assert len(res.approved_actions) >= 4
    assert all(a.verification_status == "Source-supported" for a in res.approved_actions)


def test_unmatched_hallucinated_evidence_downgrades_verification_status(kb: KnowledgeBase) -> None:
    text = "Water is rising outside my house."
    screen = run_safety_screen(text)
    extraction = _make_extraction(
        facts=[
            ExtractedFact(
                name="victim_count",
                value="50 people injured",
                evidence="50 people are injured on the roof",
            )
        ]
    )
    route = route_incident(
        kb,
        extraction.category,
        extraction.subcategory,
        [],
        screen.matched_categories,
        False,
    )
    res = verify_incident(
        kb=kb,
        route=route,
        safety_screen=screen,
        raw_input=text,
        extraction=extraction,
        today=dt.date(2026, 12, 9),
    )
    assert res.report.evidence_unmatched_count == 1
    assert res.verified_facts[0].evidence_verified_in_input is False
    assert res.report.overall_status == "Needs confirmation"


def test_fabricated_phone_number_in_gemini_output_is_sanitized(kb: KnowledgeBase) -> None:
    text = "Water is rising outside my house."
    screen = run_safety_screen(text)
    extraction = _make_extraction(
        summary="Water is rising. Call 9876543210 or dial 999 immediately.",
        facts=[
            ExtractedFact(
                name="helpline",
                value="Call 9998887776",
                evidence="water is rising",
            )
        ],
    )
    route = route_incident(kb, "flood", "general", [], screen.matched_categories, False)
    res = verify_incident(
        kb=kb,
        route=route,
        safety_screen=screen,
        raw_input=text,
        extraction=extraction,
        today=dt.date(2026, 12, 9),
    )
    assert "9998887776" not in res.verified_facts[0].value
    assert "[unverified-number-removed]" in res.verified_facts[0].value


def test_regional_cyclone_action_withheld_without_location_and_approved_with_location(
    kb: KnowledgeBase,
) -> None:
    text = "Strong cyclone winds are hitting outside."
    screen = run_safety_screen(text)
    extraction = _make_extraction(
        category="natural_disaster",
        subcategory="cyclone",
        facts=[ExtractedFact(name="hazard", value="cyclone winds", evidence="cyclone winds")],
        danger_indicators=[DangerIndicator(indicator="storm", severity="high", evidence="cyclone")],
    )
    route = route_incident(kb, "natural_disaster", "cyclone", [], screen.matched_categories, False)

    no_loc = verify_incident(
        kb=kb,
        route=route,
        safety_screen=screen,
        raw_input=text,
        extraction=extraction,
        explicit_location=None,
        today=dt.date(2026, 12, 9),
    )
    withheld_ids = {w["action_id"] for w in no_loc.withheld_actions}
    assert "act_cyclone_coastal_evac_regional" in withheld_ids
    assert no_loc.report.overall_status == "Needs confirmation"

    with_loc = verify_incident(
        kb=kb,
        route=route,
        safety_screen=screen,
        raw_input=text,
        extraction=extraction,
        explicit_location="Visakhapatnam, Andhra Pradesh",
        today=dt.date(2026, 12, 9),
    )
    approved_ids = {a.action_id for a in with_loc.approved_actions}
    assert "act_cyclone_coastal_evac_regional" in approved_ids


def test_multihazard_earthquake_and_fire_suppresses_conflicting_stay_indoors(
    kb: KnowledgeBase,
) -> None:
    text = "Earthquake shaking just broke a gas pipe and now our building has a fire and smoke!"
    screen = run_safety_screen(text)
    extraction = _make_extraction(
        category="fire",
        subcategory="structural_fire",
        additional_categories=["natural_disaster"],
        facts=[
            ExtractedFact(name="hazard1", value="earthquake", evidence="Earthquake shaking"),
            ExtractedFact(name="hazard2", value="fire", evidence="building has a fire"),
        ],
        danger_indicators=[],
    )
    route = route_incident(
        kb,
        "fire",
        "structural_fire",
        ["natural_disaster"],
        screen.matched_categories,
        False,
    )
    res = verify_incident(
        kb=kb,
        route=route,
        safety_screen=screen,
        raw_input=text,
        extraction=extraction,
        today=dt.date(2026, 12, 9),
    )
    approved_ids = {a.action_id for a in res.approved_actions}
    withheld_ids = {w["action_id"] for w in res.withheld_actions}
    assert "act_fire_evacuate_stairs" in approved_ids
    assert "act_eq_drop_cover_hold" in withheld_ids
    assert "act_eq_drop_cover_hold" not in approved_ids


def test_expired_sources_withhold_dependent_actions(kb: KnowledgeBase) -> None:
    text = "Water is rising outside my house."
    screen = run_safety_screen(text)
    extraction = _make_extraction(
        facts=[ExtractedFact(name="hazard", value="rising water", evidence="water is rising")]
    )
    route = route_incident(kb, "flood", "general", [], screen.matched_categories, False)
    res = verify_incident(
        kb=kb,
        route=route,
        safety_screen=screen,
        raw_input=text,
        extraction=extraction,
        today=dt.date(2028, 1, 1),
    )
    assert len(res.approved_actions) == 0
    assert res.report.overall_status == "Verification unavailable"


def test_unsupported_vertical_returns_unverified_and_zero_actions(kb: KnowledgeBase) -> None:
    text = "Can you help me debug a Python sorting algorithm for my assignment?"
    screen = run_safety_screen(text)
    extraction = _make_extraction(
        category="unsupported",
        subcategory="general",
        urgency="low",
        immediate_danger=False,
        facts=[],
        danger_indicators=[],
        out_of_vertical_scope=True,
    )
    route = route_incident(kb, "unsupported", "general", [], screen.matched_categories, True)
    res = verify_incident(
        kb=kb,
        route=route,
        safety_screen=screen,
        raw_input=text,
        extraction=extraction,
        today=dt.date(2026, 12, 9),
    )
    assert route.is_supported is False
    assert len(res.approved_actions) == 0
    assert res.report.overall_status == "Unverified"


def test_historical_event_withholds_active_emergency_actions(kb: KnowledgeBase) -> None:
    text = "Last year our house flooded and water was rising inside."
    screen = run_safety_screen(text)
    extraction = _make_extraction(
        temporality="historical",
        urgency="low",
        immediate_danger=False,
        facts=[ExtractedFact(name="time", value="last year", evidence="Last year")],
        danger_indicators=[],
    )
    route = route_incident(kb, "flood", "general", [], screen.matched_categories, False)
    res = verify_incident(
        kb=kb,
        route=route,
        safety_screen=screen,
        raw_input=text,
        extraction=extraction,
        today=dt.date(2026, 12, 9),
    )
    assert res.temporality == "historical"
    assert res.immediate_danger is False
    assert len(res.approved_actions) == 0


def test_all_14_verification_stages_reported(kb: KnowledgeBase) -> None:
    text = "Road crash on highway, one injured."
    screen = run_safety_screen(text)
    extraction = _make_extraction(
        category="road_accident",
        subcategory="highway",
        facts=[ExtractedFact(name="crash", value="road crash", evidence="Road crash")],
        danger_indicators=[],
    )
    route = route_incident(kb, "road_accident", "highway", [], screen.matched_categories, False)
    res = verify_incident(
        kb=kb,
        route=route,
        safety_screen=screen,
        raw_input=text,
        extraction=extraction,
        today=dt.date(2026, 12, 9),
    )
    assert [s.stage_number for s in res.report.stages] == list(range(1, 15))


def test_flood_floor_is_not_heat_illness(kb: KnowledgeBase) -> None:
    text = "Water is rising in our ground floor room. My mother has difficulty walking."
    screen = run_safety_screen(text)
    extraction = _make_extraction(
        additional_categories=["medical_emergency", "public_safety_hazard"],
        danger_indicators=[],
    )
    route = route_incident(
        kb, "flood", "general", extraction.additional_categories, screen.matched_categories, False
    )
    res = verify_incident(
        kb, route, screen, raw_input=text, extraction=extraction,
        today=dt.date(2026, 12, 9),
    )
    assert "heat_illness" not in res.confirmed_context
    assert "medical_distress" not in res.confirmed_context
    assert not any(a.category == "medical_emergency" for a in res.approved_actions)
    assert any(a.action_id == "act_call_112_immediate" for a in res.approved_actions)
    assert sum(a.action_id.startswith("act_call_112_") for a in res.approved_actions) == 1


def test_multiple_hazards_have_one_primary_112_action(kb: KnowledgeBase) -> None:
    text = "Water is rising and I cannot open the door."
    screen = run_safety_screen(text)
    extraction = _make_extraction(additional_categories=["trapped_structural"])
    route = route_incident(
        kb, "flood", "general", ["trapped_structural"], screen.matched_categories, False
    )
    res = verify_incident(
        kb, route, screen, raw_input=text, extraction=extraction,
        today=dt.date(2026, 12, 9),
    )
    assert sum(a.action_id.startswith("act_call_112_") for a in res.approved_actions) == 1
    assert any("Duplicate 112 call" in w["reason"] for w in res.withheld_actions)
    assert res.report.approved_action_count == len(res.approved_actions)


def test_real_heat_illness_retains_relevant_action(kb: KnowledgeBase) -> None:
    text = "My friend has heatstroke and fainted."
    screen = run_safety_screen(text)
    extraction = _make_extraction(
        category="medical_emergency", subcategory="heatstroke", facts=[], danger_indicators=[]
    )
    route = route_incident(
        kb, "medical_emergency", "heatstroke", [], screen.matched_categories, False
    )
    res = verify_incident(
        kb, route, screen, raw_input=text, extraction=extraction,
        today=dt.date(2026, 12, 9),
    )
    assert "heat_illness" in res.confirmed_context
    assert "act_med_heat_cooling" in {a.action_id for a in res.approved_actions}



def test_unmatched_danger_not_presented_as_evidence(kb: KnowledgeBase) -> None:
    text = "Water is rising in my room."
    screen = run_safety_screen(text)
    extraction = _make_extraction(
        danger_indicators=[
            DangerIndicator(indicator="unsupported medical claim", evidence=""),
            DangerIndicator(indicator="unsupported fire claim", evidence="building on fire"),
        ]
    )
    route = route_incident(kb, "flood", "general", [], screen.matched_categories, False)
    res = verify_incident(
        kb, route, screen, raw_input=text, extraction=extraction,
        today=dt.date(2026, 12, 9),
    )
    assert all("unsupported" not in item.indicator for item in res.verified_danger_indicators)


def test_clarifications_do_not_request_contact_details(kb: KnowledgeBase) -> None:
    from services.action_generator import build_clarification_questions

    text = "Water is rising in my room."
    screen = run_safety_screen(text)
    extraction = _make_extraction(
        missing_information=["Contact phone number", "Exact street address", "Water depth"],
    )
    route = route_incident(kb, "flood", "general", [], screen.matched_categories, False)
    res = verify_incident(
        kb, route, screen, raw_input=text, extraction=extraction,
        today=dt.date(2026, 12, 9),
    )
    questions = build_clarification_questions(kb, route, res, extraction, None)
    assert all("phone" not in q.lower() and "street address" not in q.lower() for q in questions)
    assert any("water depth" in q.lower() for q in questions)
