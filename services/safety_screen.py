"""Immediate deterministic pre-Gemini safety screening.

This module never replaces Gemini or professional emergency services. It provides
contextual, zero-latency danger screening, minimization contradiction detection,
and temporality awareness (historical, hypothetical, negated vs active risk).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from schemas import TemporalityStatus

# Context modifier patterns (English + Hindi + Hinglish)
_HYPOTHETICAL_RE = re.compile(
    r"\b(what if|suppose|hypothetically|in case of|would happen if|imagine if|"
    r"mock drill|fire drill|safety drill|training exercise|movie scene|story|"
    r"agar aisa ho|agar kabhi|kya hoga agar)\b",
    re.IGNORECASE,
)

_HISTORICAL_RE = re.compile(
    r"\b(yesterday|last night|last week|last month|last year|years ago|months ago|"
    r"in 20\d{2}|in 19\d{2}|previously|earlier this year|used to|"
    r"kal hua tha|pichle saal|pehle hua tha|tha pehle)\b",
    re.IGNORECASE,
)

_ACTIVE_PRESENT_RE = re.compile(
    r"\b(right now|currently|happening now|at the moment|as we speak|abhi|"
    r"is rising|cannot open|can't open|help me|please help|someone help|"
    r"badh raha|fansa hua|fanse hue)\b",
    re.IGNORECASE,
)

_NEGATED_SITUATION_RE = re.compile(
    r"\b(false alarm|no emergency|no one is hurt|nobody is injured|everyone is safe|"
    r"not on fire|no fire|no flood|not trapped|no leak|koi khatra nahi|sab surakshit)\b",
    re.IGNORECASE,
)

# Reassurance / minimization phrases that may contradict concurrent hazards
_REASSURANCE_RE = re.compile(
    r"\b(i am fine|i'm fine|im fine|i am ok|i'm ok|im ok|i am okay|no big deal|"
    r"don't worry|dont worry|do not worry|nothing serious|just a little|not serious|"
    r"no need to panic|minor issue|probably nothing|mai thik hu|main theek hoon|"
    r"sab thik hai|koi baat nahi|chinta mat karo|tension mat lo|tension na lo)\b",
    re.IGNORECASE,
)

# Domain-specific immediate hazard patterns (checked with local negation awareness)
_HAZARD_PATTERNS: dict[str, tuple[re.Pattern[str], str]] = {
    "flood": (
        re.compile(
            r"\b(water(?: is| level)? rising|rising (?:flood ?)?water|flood(?:waters?|ing|ed|s)?|"
            r"submerged|chest deep|waist deep|neck deep|water entering|"
            r"pani badh raha|paani bhar|pa?ani ghus raha|baadh|doob)\b",
            re.IGNORECASE,
        ),
        "Active floodwater or rising water level reported",
    ),
    "trapped_structural": (
        re.compile(
            r"\b(cannot open(?: the)? door|can't open(?: the)? door|door (?:is )?(?:jammed|stuck|locked)|"
            r"trapped|stuck inside|building collaps(?:e|ed|ing)|roof fell|wall collapsed|"
            r"lift stuck|elevator stuck|under rubble|debris|"
            r"darwaza nahi khul|darwa[zj]a jam(?: ho gaya)?|fansa|fanse|andar band|chhat gir|imarat gir)\b",
            re.IGNORECASE,
        ),
        "Entrapment or structural collapse indicator reported",
    ),
    "fire": (
        re.compile(
            r"\b(on fire|fire (?:in|at|broke out)|flames|thick smoke|smoke filling|"
            r"clothes caught fire|burning|cylinder blast|gas leak|smell gas|"
            r"aag lag|dhua|dhuan|gas leakage)\b",
            re.IGNORECASE,
        ),
        "Active fire, heavy smoke, or gas leak hazard reported",
    ),
    "medical_emergency": (
        re.compile(
            r"\b(not breathing|stopped breathing|can't breathe|cannot breathe|unconscious|"
            r"unresponsive|fainted|severe bleeding|heavy bleeding|won't stop bleeding|"
            r"chest pain|heart attack|stroke|choking|snake ?bite|poisoning|severe burn|drowning|"
            r"saans nahi|behosh|khoon beh|zeher|saamp ne kata)\b",
            re.IGNORECASE,
        ),
        "Life-threatening medical symptom reported",
    ),
    "road_accident": (
        re.compile(
            r"\b(car crash|road accident|highway crash|bike accident|bus overturned|"
            r"truck hit|collision|run over|hit by a|bleeding on road|"
            r"sadak hadsa|accident ho gaya|takkar)\b",
            re.IGNORECASE,
        ),
        "Road traffic collision or injured person on roadway reported",
    ),
    "natural_disaster": (
        re.compile(
            r"\b(earthquake|tremors|shaking strongly|cyclone|landslide|mudslide|"
            r"lightning struck|cloudburst|bhukamp|toofan|bhooskhalan)\b",
            re.IGNORECASE,
        ),
        "Severe natural hazard event reported",
    ),
    "public_safety_hazard": (
        re.compile(
            r"\b(live wire|fallen power line|electric shock|electrocution|sparks in water|"
            r"open manhole|sinkhole|chemical spill|toxic fumes|attacked|assault|"
            r"bijli ka taar|switchboard ke paas (?:bhi )?pa?ani|current|manhole)\b",
            re.IGNORECASE,
        ),
        "Dangerous infrastructure or immediate public safety threat reported",
    ),
}


@dataclass(frozen=True)
class SafetyScreenResult:
    """Output of immediate pre-Gemini safety screening."""

    immediate_danger_suspected: bool
    matched_categories: tuple[str, ...]
    matched_signals: tuple[dict[str, str], ...]
    minimization_contradiction_detected: bool
    reassurance_quote: str | None
    contradiction_reason: str | None
    temporality_hint: TemporalityStatus
    screening_note: str


def _is_locally_negated(text: str, match_start: int) -> bool:
    """Check a short preceding window for local negation like 'no fire' or 'not bleeding'."""
    prefix = text[max(0, match_start - 25) : match_start].lower()
    return bool(re.search(r"\b(no|not|never|without|nahi|nahin|false)\s+$", prefix))


def run_safety_screen(text: str) -> SafetyScreenResult:
    """Screen arbitrary user text for immediate hazard signals and contradictions."""
    has_hypothetical = bool(_HYPOTHETICAL_RE.search(text))
    has_historical = bool(_HISTORICAL_RE.search(text))
    has_active = bool(_ACTIVE_PRESENT_RE.search(text))
    has_global_negation = bool(_NEGATED_SITUATION_RE.search(text))

    matched_categories: list[str] = []
    matched_signals: list[dict[str, str]] = []

    for category, (pattern, description) in _HAZARD_PATTERNS.items():
        for match in pattern.finditer(text):
            if _is_locally_negated(text, match.start()):
                continue
            matched_categories.append(category)
            matched_signals.append(
                {
                    "category": category,
                    "description": description,
                    "evidence": match.group(0),
                }
            )
            break

    reassurance_match = _REASSURANCE_RE.search(text)
    reassurance_quote = reassurance_match.group(0) if reassurance_match else None

    # Determine temporality conservatively
    if has_global_negation and not matched_signals:
        temporality: TemporalityStatus = "negated"
    elif has_hypothetical and not has_active:
        temporality = "hypothetical"
    elif has_historical and not has_active:
        temporality = "historical"
    elif matched_signals or has_active:
        temporality = "current"
    else:
        temporality = "unclear"

    active_hazards_present = bool(matched_signals) and temporality in {"current", "unclear"}

    minimization_contradiction = bool(reassurance_quote and active_hazards_present)
    contradiction_reason = None
    if minimization_contradiction and matched_signals:
        contradiction_reason = (
            f"User stated '{reassurance_quote}', which conflicts with reported danger "
            f"indicator '{matched_signals[0]['evidence']}'."
        )

    immediate_danger = active_hazards_present

    if immediate_danger:
        screening_note = (
            "Preliminary safety screening detected potential immediate danger indicators. "
            "Call 112 immediately if anyone is at risk."
        )
    elif temporality in {"historical", "hypothetical", "negated"}:
        screening_note = (
            f"Preliminary screening notes {temporality} context; verify whether any active "
            "danger currently exists."
        )
    else:
        screening_note = (
            "Preliminary screening found no explicit immediate-danger phrase. Absence of "
            "detected indicators does not mean a situation is safe."
        )

    return SafetyScreenResult(
        immediate_danger_suspected=immediate_danger,
        matched_categories=tuple(matched_categories),
        matched_signals=tuple(matched_signals),
        minimization_contradiction_detected=minimization_contradiction,
        reassurance_quote=reassurance_quote,
        contradiction_reason=contradiction_reason,
        temporality_hint=temporality,
        screening_note=screening_note,
    )
