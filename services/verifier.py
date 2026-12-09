"""Deterministic multi-stage verification engine for LifeBridge AI.

Gemini never determines final verification status. Every extracted fact,
contradiction, urgency rating, and candidate emergency action is independently
checked against user evidence, safety rules, geographical scope, contextual
prerequisites, hazard conflicts, and curated authoritative source validity.
"""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass

from schemas import (
    ActionRecord,
    ApprovedActionOutput,
    ContradictionFinding,
    DangerIndicator,
    GeminiIncidentExtraction,
    TemporalityStatus,
    UrgencyLevel,
    VerificationReport,
    VerificationStageResult,
    VerificationStatus,
    VerifiedFactItem,
)
from services.domain_router import DomainRouteResult
from services.knowledge_service import KnowledgeBase
from services.safety_screen import SafetyScreenResult

_PRIORITY_ORDER: dict[str, int] = {
    "critical": 1,
    "high": 2,
    "medium": 3,
    "low": 4,
}

_URGENCY_RANK: dict[UrgencyLevel, int] = {
    "critical": 4,
    "high": 3,
    "medium": 2,
    "low": 1,
    "unknown": 0,
}

# Matches phone-like patterns (e.g., 10-digit mobile, 100/101/108/112/1800..., +91...)
_PHONE_MENTION_RE = re.compile(
    r"(?:\+?\d[\d\s\-]{7,14}\d|\b(?:call|dial|helpline|number|phone)\s*[:\-]?\s*(\d{3,11})\b)",
    re.IGNORECASE,
)
_STANDALONE_SHORT_CODE_RE = re.compile(r"\b\d{3,5}\b")


def _normalize_text(text: str) -> str:
    """Normalize text for deterministic substring evidence matching."""
    lowered = text.lower()
    lowered = re.sub(r"[\u2018\u2019\u201c\u201d'\"]", "", lowered)
    lowered = re.sub(r"\s+", " ", lowered).strip()
    return lowered


def verify_evidence_in_input(evidence: str, raw_input: str) -> bool:
    """Return True if non-empty evidence quote corresponds to the user's input."""
    cleaned = _normalize_text(evidence).strip(".,;:!? ")
    if len(cleaned) < 2:
        return False
    normalized_input = _normalize_text(raw_input)
    if cleaned in normalized_input:
        return True
    # Allow minor punctuation differences within short quotes
    stripped_evidence = re.sub(r"[^\w\s]", "", cleaned)
    stripped_input = re.sub(r"[^\w\s]", "", normalized_input)
    return len(stripped_evidence) >= 3 and stripped_evidence in stripped_input


def sanitize_unapproved_phone_numbers(
    text: str,
    raw_input: str,
    approved_numbers: set[str],
) -> str:
    """Remove any unapproved phone numbers invented outside user text and approved KB."""
    if not text:
        return text

    def _replace_match(match: re.Match[str]) -> str:
        full = match.group(0)
        digits_only = re.sub(r"\D", "", full)
        if digits_only in approved_numbers:
            return full
        if digits_only and digits_only in re.sub(r"\D", "", raw_input):
            return full
        return "[unverified-number-removed]"

    sanitized = _PHONE_MENTION_RE.sub(_replace_match, text)

    def _replace_short(match: re.Match[str]) -> str:
        num = match.group(0)
        if num in approved_numbers or num in raw_input:
            return num
        # Only filter 3-digit emergency-like codes (e.g. 911, 999, 100) if preceded by helpline context
        start = max(0, match.start() - 25)
        ctx = sanitized[start : match.start()].lower()
        if any(tok in ctx for tok in ("call", "dial", "helpline", "emergency", "number")):
            return "[unverified-number-removed]"
        return num

    return _STANDALONE_SHORT_CODE_RE.sub(_replace_short, sanitized)


@dataclass(frozen=True)
class VerificationResult:
    """Structured output produced by the 14-stage verification engine."""

    urgency: UrgencyLevel
    immediate_danger: bool
    temporality: TemporalityStatus
    verified_facts: tuple[VerifiedFactItem, ...]
    verified_danger_indicators: tuple[DangerIndicator, ...]
    verified_contradictions: tuple[ContradictionFinding, ...]
    confirmed_context: frozenset[str]
    location_confirmed: bool
    approved_actions: tuple[ApprovedActionOutput, ...]
    withheld_actions: tuple[dict[str, str], ...]
    report: VerificationReport
    requested_clarification_reasons: tuple[str, ...]


def _derive_confirmed_context(
    raw_input: str,
    extraction: GeminiIncidentExtraction | None,
    safety_screen: SafetyScreenResult,
    route: DomainRouteResult,
    explicit_location: str | None,
    manual_conditions: list[str] | None,
) -> tuple[set[str], bool]:
    """Build deterministic context flags from verified input, location, and screening."""
    context: set[str] = set()
    lower_input = raw_input.lower() if raw_input else ""

    if manual_conditions:
        context.update(manual_conditions)

    # Check location verification (never accept hallucinated Gemini locations)
    location_confirmed = bool(
        explicit_location
        or (
            extraction
            and extraction.location_mentioned
            and extraction.location_scope in {"city_or_locality", "state"}
            and verify_evidence_in_input(extraction.location_mentioned, raw_input)
        )
    )

    if location_confirmed:
        context.add("location_confirmed")

    # Derive grounded hazard conditions from input + verified extraction + safety screen
    active_cats = set(route.active_categories)
    if "flood" in active_cats:
        context.add("flood_hazard")
        context.add("rising_water_or_flooding")
        if any(w in lower_input for w in ("house", "room", "door", "indoor", "inside", "home", "ghar")):
            context.add("indoor_flooding_or_electrical_risk")
    if "fire" in active_cats:
        context.add("active_fire_or_smoke")
        context.add("building_fire")
        if any(w in lower_input for w in ("smoke", "dhua", "dhuan", "suffocat", "choking")):
            context.add("smoke_present")
        if any(w in lower_input for w in ("gas", "lpg", "cylinder", "smell gas")):
            context.add("gas_leak_suspected")
        if any(w in lower_input for w in ("electrical", "short circuit", "wire", "oil", "grease", "pan", "stove")):
            context.add("electrical_or_oil_fire")
    if "trapped_structural" in active_cats:
        context.add("trapped_context")
        context.add("trapped_indoors")
        if any(w in lower_input for w in ("debris", "rubble", "collapsed", "fell on", "buried", "malba")):
            context.add("under_debris")
    if "medical_emergency" in active_cats:
        # A model category alone is not evidence of an acute medical condition.
        # Manual selection is an explicit user assertion of the broad category.
        def _positive_match(pattern: str) -> bool:
            for match in re.finditer(pattern, lower_input):
                prefix = lower_input[max(0, match.start() - 35):match.start()]
                suffix = lower_input[match.end():match.end() + 20]
                if re.search(r"\b(?:no|not|without|denies|never|no signs of)\s+$", prefix):
                    continue
                if re.match(r"\s+(?:nahi|nahin|nhi)\b", suffix):
                    continue
                return True
            return False

        heat = _positive_match(
            r"\b(?:heatstroke|heat stroke|heat exhaustion|sunstroke|loo\s+lag\w*)\b"
        )
        thermal = _positive_match(
            r"\b(?:thermal burn|scald(?:ed)?|burned by (?:hot water|flame|fire)|"
            r"burnt by (?:hot water|flame|fire))\b"
        )
        if (
            extraction is None
            or "medical_emergency" in safety_screen.matched_categories
            or heat
            or thermal
            or "heat_illness" in context
            or "thermal_burn" in context
        ):
            context.add("medical_distress")
        if heat:
            context.add("heat_illness")
        if thermal:
            context.add("thermal_burn")
    if "road_accident" in active_cats:
        context.add("road_crash")
    if "natural_disaster" in active_cats:
        context.add("natural_hazard")
        sub = (route.subcategory or "").lower()
        if "earthquake" in sub or any(w in lower_input for w in ("earthquake", "tremor", "shaking", "bhukamp")):
            context.add("earthquake_active")
        if "cyclone" in sub or any(w in lower_input for w in ("cyclone", "typhoon", "storm surge", "toofan")):
            context.add("cyclone_active")
        if "landslide" in sub or any(w in lower_input for w in ("landslide", "mudslide", "bhooskhalan")):
            context.add("landslide_active")
    if "public_safety_hazard" in active_cats:
        context.add("public_safety_hazard")
        if any(w in lower_input for w in ("power line", "live wire", "electric", "current", "bijli")):
            context.add("electrical_hazard")

    if safety_screen.immediate_danger_suspected or route.is_supported:
        context.add("active_or_unclear_incident")

    return context, location_confirmed


def _evaluate_action(
    action: ActionRecord,
    kb: KnowledgeBase,
    country: str,
    active_categories: set[str],
    confirmed_context: set[str],
    location_confirmed: bool,
    today: dt.date,
) -> tuple[ApprovedActionOutput | None, str | None, str | None]:
    """Evaluate a single candidate action through stages 7-12.

    Returns (approved_action, withhold_reason, clarification_hint).
    """
    # A jammed flood exit is not evidence of earthquake-related structural damage.
    # This record currently relies on earthquake guidance; withhold in flood cases.
    if action.action_id == "act_trapped_stay_put_flood_door" and "flood" in active_categories:
        return None, "Source applicability not established for a flood-related blocked exit.", None

    # Stage 8: Geographical applicability
    if action.country != country.upper():
        return None, f"Action applies to {action.country}, not {country.upper()}.", None
    if action.requires_regional_confirmation and not location_confirmed:
        return (
            None,
            "State/district-specific guidance withheld until location applicability is confirmed.",
            "Please share your city, district, or state if you need regional storm-surge or local authority guidance.",
        )

    # Applicability is distinct from source validity. Every listed condition
    # must be supported before a candidate may become a user action.
    missing_applicability = [
        ctx for ctx in action.applicability_conditions if ctx not in confirmed_context
    ]
    if missing_applicability:
        return (
            None,
            f"Withheld because applicability context ({', '.join(missing_applicability)}) is not established.",
            None,
        )

    # Stage 9: Prerequisites & missing context
    missing_ctx = [ctx for ctx in action.required_confirmed_context if ctx not in confirmed_context]
    if missing_ctx:
        return (
            None,
            f"Withheld because specific situation context ({', '.join(missing_ctx)}) is not yet confirmed.",
            f"Clarify whether {', '.join(ctx.replace('_', ' ') for ctx in missing_ctx)} applies.",
        )

    # Stage 10: Safety exclusions and multi-hazard conflict resolution
    excluded = [ctx for ctx in action.excluded_when_conditions if ctx in confirmed_context]
    if excluded:
        return (
            None,
            f"Withheld due to safety exclusion condition: {', '.join(excluded)}.",
            None,
        )

    conflicts = [cat for cat in action.conflicts_with_categories if cat in active_categories]
    if conflicts:
        return (
            None,
            f"Withheld because concurrent hazard ({', '.join(conflicts)}) creates conflicting safety priority.",
            None,
        )

    # Stage 7 & 11: Source existence, active status, review status, and expiry
    source_refs: list[dict[str, str]] = []
    for source_id in action.supporting_source_ids:
        src = kb.get_source(source_id)
        if src is None:
            return None, f"Supporting source '{source_id}' not found in knowledge base.", None
        if not src.active or src.review_status != "reviewed":
            return None, f"Supporting source '{source_id}' is inactive or unreviewed.", None
        if src.country != country.upper():
            return None, f"Supporting source '{source_id}' is not applicable to {country.upper()}.", None
        try:
            expires_at = dt.date.fromisoformat(src.review_expires_at)
        except ValueError:
            return None, f"Supporting source '{source_id}' has invalid expiry date.", None
        if expires_at < today:
            return None, f"Supporting source '{source_id}' review expired on {src.review_expires_at}.", None
        if action.action_id not in src.supported_action_ids:
            return None, f"Supporting source '{source_id}' does not explicitly list action '{action.action_id}'.", None

        source_refs.append(
            {
                "source_id": src.source_id,
                "organization": src.organization_name,
                "title": src.title,
                "url": src.url,
                "review_date": src.review_date,
                "geographical_region": src.geographical_region,
            }
        )

    approved = ApprovedActionOutput(
        action_id=action.action_id,
        category=action.category,
        title=action.title,
        instructions=action.instructions,
        priority=action.priority,
        priority_rank=_PRIORITY_ORDER[action.priority],
        supporting_source_ids=list(action.supporting_source_ids),
        source_references=source_refs,
        verification_status="Source-supported",
    )
    return approved, None, None


def verify_incident(
    kb: KnowledgeBase,
    route: DomainRouteResult,
    safety_screen: SafetyScreenResult,
    raw_input: str = "",
    extraction: GeminiIncidentExtraction | None = None,
    explicit_location: str | None = None,
    country: str = "IN",
    manual_conditions: list[str] | None = None,
    today: dt.date | None = None,
) -> VerificationResult:
    """Execute the 14-stage deterministic verification pipeline."""
    current_date = today or dt.date.today()
    stages: list[VerificationStageResult] = []
    approved_numbers = {c.phone_number for c in kb.get_emergency_contacts(country)}

    # Stage 1 & 2: Input and schema validation already verified upstream
    stages.append(
        VerificationStageResult(
            stage_number=1,
            stage_name="Input validation",
            passed=True,
            detail="Request size, encoding, and payload schema validated.",
        )
    )
    stages.append(
        VerificationStageResult(
            stage_number=2,
            stage_name="Extraction schema validation",
            passed=True,
            detail=(
                "Gemini JSON validated strictly against Pydantic extraction schema."
                if extraction is not None
                else "Manual deterministic fallback selection validated (no Gemini call used)."
            ),
        )
    )

    # Stage 3: Evidence matching against user report
    verified_facts: list[VerifiedFactItem] = []
    matched_count = 0
    unmatched_count = 0
    if extraction is not None:
        for fact in extraction.facts:
            matched = verify_evidence_in_input(fact.evidence, raw_input)
            if matched:
                matched_count += 1
            else:
                unmatched_count += 1
            verified_facts.append(
                VerifiedFactItem(
                    name=sanitize_unapproved_phone_numbers(fact.name, raw_input, approved_numbers),
                    value=sanitize_unapproved_phone_numbers(fact.value, raw_input, approved_numbers),
                    evidence=fact.evidence,
                    evidence_verified_in_input=matched,
                    provenance="user_reported_via_gemini",
                )
            )
    else:
        cat_meta = kb.get_category(route.primary_category)
        cat_label = str(cat_meta["display_name"]) if cat_meta else route.primary_category
        verified_facts.append(
            VerifiedFactItem(
                name="manual_selected_category",
                value=cat_label,
                evidence="Manual user category selection",
                evidence_verified_in_input=True,
                provenance="user_manual_selection",
            )
        )
        matched_count = 1

    stages.append(
        VerificationStageResult(
            stage_number=3,
            stage_name="Evidence verification against input",
            passed=unmatched_count == 0,
            detail=f"{matched_count} extracted fact quote(s) matched input; {unmatched_count} unmatched.",
        )
    )

    # Stage 4: Uncertainty, temporality, negation & contradiction analysis
    verified_dangers: list[DangerIndicator] = []
    if extraction is not None:
        for danger in extraction.danger_indicators:
            if danger.evidence and verify_evidence_in_input(danger.evidence, raw_input):
                verified_dangers.append(
                    DangerIndicator(
                        indicator=sanitize_unapproved_phone_numbers(danger.indicator, raw_input, approved_numbers),
                        severity=danger.severity,
                        evidence=danger.evidence,
                    )
                )

    for sig in safety_screen.matched_signals:
        if not any(sig["evidence"].lower() in d.evidence.lower() for d in verified_dangers if d.evidence):
            verified_dangers.append(
                DangerIndicator(
                    indicator=sig["description"],
                    severity="high" if safety_screen.immediate_danger_suspected else "medium",
                    evidence=sig["evidence"],
                )
            )

    verified_contradictions: list[ContradictionFinding] = []
    if extraction is not None:
        for item in extraction.contradictions:
            if not (
                verify_evidence_in_input(item.evidence, raw_input)
                and verify_evidence_in_input(item.user_reassurance, raw_input)
                and verify_evidence_in_input(item.conflicting_danger, raw_input)
            ):
                continue
            verified_contradictions.append(
                ContradictionFinding(
                    description=sanitize_unapproved_phone_numbers(item.description, raw_input, approved_numbers),
                    user_reassurance=item.user_reassurance,
                    conflicting_danger=item.conflicting_danger,
                    evidence=item.evidence,
                )
            )

    if (
        safety_screen.minimization_contradiction_detected
        and safety_screen.contradiction_reason
        and not verified_contradictions
    ):
        verified_contradictions.append(
            ContradictionFinding(
                description=safety_screen.contradiction_reason,
                user_reassurance=safety_screen.reassurance_quote or "",
                conflicting_danger=(
                    safety_screen.matched_signals[0]["evidence"]
                    if safety_screen.matched_signals
                    else ""
                ),
                evidence=safety_screen.reassurance_quote or "",
            )
        )

    # Resolve temporality conservatively (never override non-current unless active cues exist)
    if extraction is None:
        temporality: TemporalityStatus = "current"
    elif safety_screen.temporality_hint in {"historical", "hypothetical", "negated"} and extraction.temporality in {
        "historical",
        "hypothetical",
        "negated",
        "unclear",
    }:
        temporality = safety_screen.temporality_hint
    else:
        temporality = extraction.temporality

    # Deterministic urgency assessment (never allow minimization to downgrade active danger)
    if extraction is None:
        cat_meta = kb.get_category(route.primary_category)
        raw_urg = str(cat_meta.get("default_urgency", "high")) if cat_meta else "unknown"
        urgency: UrgencyLevel = raw_urg if raw_urg in _URGENCY_RANK else "unknown"  # type: ignore[assignment]
        immediate_danger = urgency in {"critical", "high"}
    else:
        urgency = extraction.urgency
        immediate_danger = extraction.immediate_danger

    if temporality in {"historical", "hypothetical", "negated"}:
        immediate_danger = False
        if _URGENCY_RANK[urgency] >= _URGENCY_RANK["high"]:
            urgency = "low"
    elif verified_contradictions and (verified_dangers or safety_screen.immediate_danger_suspected):
        # Escalate minimized danger deterministically
        min_target: UrgencyLevel = (
            "critical"
            if any(c in {"trapped_structural", "fire", "medical_emergency", "flood"} for c in route.active_categories)
            else "high"
        )
        if _URGENCY_RANK[urgency] < _URGENCY_RANK[min_target]:
            urgency = min_target
        immediate_danger = True
    elif safety_screen.immediate_danger_suspected and _URGENCY_RANK[urgency] < _URGENCY_RANK["high"]:
        urgency = "high"
        immediate_danger = True

    stages.append(
        VerificationStageResult(
            stage_number=4,
            stage_name="Temporality, negation, and contradiction analysis",
            passed=True,
            detail=(
                f"Temporality='{temporality}', urgency='{urgency}', "
                f"contradictions={len(verified_contradictions)}."
            ),
        )
    )

    # Stage 5: Category & multi-hazard resolution
    stages.append(
        VerificationStageResult(
            stage_number=5,
            stage_name="Incident domain routing",
            passed=route.is_supported,
            detail=route.routing_reason,
        )
    )

    confirmed_context, location_confirmed = _derive_confirmed_context(
        raw_input=raw_input,
        extraction=extraction,
        safety_screen=safety_screen,
        route=route,
        explicit_location=explicit_location,
        manual_conditions=manual_conditions,
    )
    if temporality in {"historical", "hypothetical", "negated"}:
        confirmed_context.add("historical_or_hypothetical_only")

    # Stage 6: Candidate action retrieval
    candidates: list[ActionRecord] = []
    if route.is_supported and temporality not in {"historical", "hypothetical", "negated"}:
        candidates = kb.get_candidate_actions(list(route.active_categories), country=country)

    stages.append(
        VerificationStageResult(
            stage_number=6,
            stage_name="Candidate action retrieval",
            passed=bool(candidates) or not route.is_supported or temporality != "current",
            detail=f"Retrieved {len(candidates)} candidate action(s) from reviewed knowledge base.",
        )
    )

    # Stages 7-12: Evaluate every candidate action deterministically
    approved: list[ApprovedActionOutput] = []
    withheld: list[dict[str, str]] = []
    clarification_reasons: list[str] = []
    active_cat_set = set(route.active_categories)

    source_failures = 0
    geo_failures = 0
    prereq_failures = 0
    conflict_failures = 0

    for candidate in candidates:
        approved_item, reason, clarif = _evaluate_action(
            action=candidate,
            kb=kb,
            country=country,
            active_categories=active_cat_set,
            confirmed_context=confirmed_context,
            location_confirmed=location_confirmed,
            today=current_date,
        )
        if approved_item is not None:
            approved.append(approved_item)
        elif reason is not None:
            withheld.append(
                {
                    "action_id": candidate.action_id,
                    "title": candidate.title,
                    "reason": reason,
                }
            )
            low_reason = reason.lower()
            if "source" in low_reason or "expired" in low_reason:
                source_failures += 1
            elif "location" in low_reason or "regional" in low_reason:
                geo_failures += 1
            elif "context" in low_reason:
                prereq_failures += 1
            elif "conflict" in low_reason or "exclusion" in low_reason:
                conflict_failures += 1
            if clarif and clarif not in clarification_reasons:
                clarification_reasons.append(clarif)

    # Keep one already-approved, source-backed emergency call in route order.
    # Record consolidated actions so the audit totals remain consistent.
    unique_actions: list[ApprovedActionOutput] = []
    emergency_call_id: str | None = None
    for item in approved:
        if item.action_id.startswith("act_call_112_"):
            if emergency_call_id is not None:
                withheld.append({
                    "action_id": item.action_id,
                    "title": item.title,
                    "reason": f"Duplicate 112 call consolidated into {emergency_call_id}.",
                })
                continue
            emergency_call_id = item.action_id
        unique_actions.append(item)
    approved = unique_actions

    stages.extend(
        [
            VerificationStageResult(
                stage_number=7,
                stage_name="Supporting source record check",
                passed=source_failures == 0,
                detail=f"Checked curated authoritative source records ({source_failures} source failure(s)).",
            ),
            VerificationStageResult(
                stage_number=8,
                stage_name="Geographical applicability check",
                passed=geo_failures == 0,
                detail=(
                    "Pan-India applicability verified; regional actions checked against confirmed location."
                    if geo_failures == 0
                    else f"Withheld {geo_failures} location-dependent action(s) pending location confirmation."
                ),
            ),
            VerificationStageResult(
                stage_number=9,
                stage_name="Action prerequisite check",
                passed=prereq_failures == 0,
                detail=f"Evaluated situational prerequisites ({prereq_failures} withheld pending clarification).",
            ),
            VerificationStageResult(
                stage_number=10,
                stage_name="Safety restrictions & multi-hazard conflict check",
                passed=True,
                detail=f"Applied safety exclusions and conflict checks ({conflict_failures} suppressed).",
            ),
            VerificationStageResult(
                stage_number=11,
                stage_name="Source review status & expiry check",
                passed=source_failures == 0,
                detail=f"Verified review status and expiry against {current_date.isoformat()}.",
            ),
            VerificationStageResult(
                stage_number=12,
                stage_name="Action approval gating",
                passed=True,
                detail=f"Approved {len(approved)} source-supported action(s); withheld {len(withheld)}.",
            ),
        ]
    )

    # Stage 13: Priority sorting
    approved.sort(key=lambda item: (item.priority_rank, item.action_id))
    stages.append(
        VerificationStageResult(
            stage_number=13,
            stage_name="Priority sorting",
            passed=True,
            detail="Sorted approved actions by critical/high/medium/low severity.",
        )
    )

    # Stage 14: Final verification status determination
    if not kb.sources_by_id or (candidates and not approved and source_failures == len(candidates)):
        overall_status: VerificationStatus = "Verification unavailable"
    elif not route.is_supported or not approved:
        overall_status = "Unverified"
    elif (
        unmatched_count > 0
        or temporality == "unclear"
        or geo_failures > 0
        or (prereq_failures > 0 and len(approved) <= 1)
    ):
        overall_status = "Needs confirmation"
    else:
        overall_status = "Source-supported"

    stages.append(
        VerificationStageResult(
            stage_number=14,
            stage_name="Final verification synthesis",
            passed=overall_status in {"Source-supported", "Needs confirmation"},
            detail=f"Assigned deterministic verification status: {overall_status}.",
        )
    )

    report = VerificationReport(
        overall_status=overall_status,
        evidence_matched_count=matched_count,
        evidence_unmatched_count=unmatched_count,
        approved_action_count=len(approved),
        withheld_actions=withheld,
        stages=stages,
        independent_fact_check_disclaimer=(
            "Verification checks guidance against curated official sources and matches quotes "
            "against the submitted text; it does not independently verify real-world events."
        ),
    )

    return VerificationResult(
        urgency=urgency,
        immediate_danger=immediate_danger,
        temporality=temporality,
        verified_facts=tuple(verified_facts),
        verified_danger_indicators=tuple(verified_dangers),
        verified_contradictions=tuple(verified_contradictions),
        confirmed_context=frozenset(confirmed_context),
        location_confirmed=location_confirmed,
        approved_actions=tuple(approved),
        withheld_actions=tuple(withheld),
        report=report,
        requested_clarification_reasons=tuple(clarification_reasons),
    )
