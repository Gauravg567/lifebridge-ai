"""Tests for immediate deterministic safety screening and contextual sensitivity."""

from __future__ import annotations

from services.safety_screen import run_safety_screen


def test_detects_minimized_flood_entrapment_contradiction() -> None:
    res = run_safety_screen("I am fine, but the water is rising and I cannot open the door.")
    assert res.immediate_danger_suspected is True
    assert res.minimization_contradiction_detected is True
    assert res.temporality_hint == "current"
    assert "flood" in res.matched_categories
    assert "trapped_structural" in res.matched_categories


def test_detects_unseen_hinglish_contradiction() -> None:
    res = run_safety_screen(
        "Sab thik hai chinta mat karo, bas kamre mein pani badh raha hai aur darwaza nahi khul raha."
    )
    assert res.immediate_danger_suspected is True
    assert res.minimization_contradiction_detected is True
    assert res.reassurance_quote is not None


def test_historical_flood_not_flagged_as_immediate_danger() -> None:
    res = run_safety_screen("Last year our street was flooded and water entered the ground floor.")
    assert res.temporality_hint == "historical"
    assert res.immediate_danger_suspected is False


def test_hypothetical_fire_not_flagged_as_immediate_danger() -> None:
    res = run_safety_screen("What if a fire breaks out on the third floor during a power cut?")
    assert res.temporality_hint == "hypothetical"
    assert res.immediate_danger_suspected is False


def test_negated_emergency_not_flagged_as_immediate_danger() -> None:
    res = run_safety_screen("False alarm, there is no fire and everyone is safe outside.")
    assert res.temporality_hint == "negated"
    assert res.immediate_danger_suspected is False


def test_ordinary_low_risk_message_never_claims_guaranteed_safe() -> None:
    res = run_safety_screen("Checking how emergency preparedness kits should be stored at home.")
    assert res.immediate_danger_suspected is False
    assert "does not mean a situation is safe" in res.screening_note.lower()


def test_multiple_simultaneous_hazards_detected() -> None:
    res = run_safety_screen("There is thick smoke from a fire and a live wire fell into floodwater outside.")
    assert res.immediate_danger_suspected is True
    assert "fire" in res.matched_categories
    assert "flood" in res.matched_categories
    assert "public_safety_hazard" in res.matched_categories
