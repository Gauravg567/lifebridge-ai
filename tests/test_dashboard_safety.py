"""Targeted regression tests for the dashboard safety update."""

from services.safety_screen import run_safety_screen


def test_hinglish_flood_reassurance_and_blocked_exit() -> None:
    report = (
        "Bhai sab bol rahe hain tension mat lo but ghar ke andar pani ghus raha hai. "
        "Main ground floor pe hoon, darwaza jam ho gaya hai, mummy ko chalne mein dikkat hai "
        "aur switchboard ke paas bhi pani aa raha hai. Bijli abhi tak chalu hai."
    )
    result = run_safety_screen(report)
    assert result.immediate_danger_suspected
    assert result.minimization_contradiction_detected
    assert "flood" in result.matched_categories
    assert "trapped_structural" in result.matched_categories
    assert "public_safety_hazard" in result.matched_categories
    assert "medical_emergency" not in result.matched_categories


def test_no_injuries_does_not_cancel_active_flood() -> None:
    result = run_safety_screen("No one is hurt but water is rising right now.")
    assert result.immediate_danger_suspected
    assert "flood" in result.matched_categories


def test_ordinary_water_supply_not_treated_as_flood() -> None:
    result = run_safety_screen("Tap se pani aa raha hai.")
    assert "flood" not in result.matched_categories
