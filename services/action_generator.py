"""Action checklist, clarification prompt, and safety limitation assembly."""

from __future__ import annotations

import re

from config import PRIVACY_NOTICE, STATIC_EMERGENCY_NOTICE, AppConfig
from schemas import AnalyzeResponse, GeminiIncidentExtraction
from services.domain_router import DomainRouteResult
from services.knowledge_service import KnowledgeBase
from services.safety_screen import SafetyScreenResult
from services.verifier import (
    VerificationResult,
    sanitize_unapproved_phone_numbers,
)

_PRIVATE_DETAIL = re.compile(
    r"\b(?:phone|mobile|telephone|contact\s+number|callback|aadhaar|aadhar|otp|"
    r"email|street\s+address|exact\s+address|home\s+address|residential\s+address|"
    r"full\s+address|personal\s+identifier|house\s+number|pin\s+code)\b",
    re.IGNORECASE,
)


def build_clarification_questions(
    kb: KnowledgeBase,
    route: DomainRouteResult,
    verification: VerificationResult,
    extraction: GeminiIncidentExtraction | None,
    explicit_location: str | None,
) -> list[str]:
    """Assemble concise, non-blocking clarification questions for missing details."""
    questions: list[str] = []
    if not route.is_supported or verification.temporality in {"historical", "hypothetical", "negated"}:
        return questions

    # Prefer a small set of safety-relevant unknowns over asking users to inspect hazards.
    if extraction is not None and route.primary_category == "flood":
        questions = [
            "If already known, is a dry, safe route to a higher floor available?",
            "How many people need rescue or help moving, including anyone with limited mobility?",
            "Has anyone been able to contact emergency responders?",
        ]
        if any("water depth" in item.lower() for item in extraction.missing_information):
            questions.append("Water depth, only if already known. Do not approach water to check.")
        return questions

    def _add(question: str) -> None:
        cleaned = question.strip()
        if (
            cleaned
            and not _PRIVATE_DETAIL.search(cleaned)
            and cleaned not in questions
            and len(questions) < 5
        ):
            questions.append(cleaned)

    for reason in verification.requested_clarification_reasons:
        _add(reason)

    if extraction is not None:
        for missing in extraction.missing_information:
            low = missing.lower()
            if "location" in low and (explicit_location or verification.location_confirmed):
                continue
            _add(f"Please clarify: {missing}")

    if route.is_supported:
        cat_meta = kb.get_category(route.primary_category)
        if cat_meta:
            for prompt in cat_meta.get("clarification_prompts", []):
                if isinstance(prompt, str):
                    if "city" in prompt.lower() and (explicit_location or verification.location_confirmed):
                        continue
                    _add(prompt)

    return questions[:4]


def build_limitations(
    route: DomainRouteResult,
    verification: VerificationResult,
    ai_analyzed: bool,
    sensitive_id_redacted: bool,
) -> list[str]:
    """Produce truthful scope and verification limitations for the response."""
    limitations: list[str] = [
        "LifeBridge AI does not independently confirm whether reported real-world events occurred.",
        "AI category labels and interpretations may be uncertain; matching a quote does not prove an interpretation is correct.",
        "Share exact location and callback details directly with emergency responders, not this application.",
        "Urgency is an advisory decision-support assessment, not an official emergency triage classification.",
        "Checking items on the action checklist tracks personal steps only and does not alert authorities.",
    ]
    if not ai_analyzed:
        limitations.insert(
            0,
            "Generated using deterministic manual fallback mode without AI analysis; select an incident category accurately or call 112 directly.",
        )
    if not route.is_supported:
        limitations.append(
            "Verified domain-specific emergency actions are unavailable because this input falls outside the Emergency and Disaster Response knowledge base."
        )
    if verification.temporality in {"historical", "hypothetical", "negated"}:
        limitations.append(
            f"Active emergency instructions were withheld because the report appears {verification.temporality}."
        )
    if verification.report.withheld_actions:
        limitations.append(
            "Some candidate actions were withheld due to applicability, source checks, safety conflicts, or duplicate emergency calls."
        )
    if sensitive_id_redacted:
        limitations.append(
            "Potential 12-digit identifier text was redacted before AI processing for privacy protection."
        )
    return limitations


def assemble_analysis_response(
    config: AppConfig,
    kb: KnowledgeBase,
    route: DomainRouteResult,
    safety_screen: SafetyScreenResult,
    verification: VerificationResult,
    raw_input: str = "",
    extraction: GeminiIncidentExtraction | None = None,
    explicit_location: str | None = None,
    country: str = "IN",
    ai_analyzed: bool = True,
    sensitive_id_redacted: bool = False,
) -> AnalyzeResponse:
    """Construct the canonical AnalyzeResponse contract."""
    contacts = kb.get_emergency_contacts(country)
    approved_numbers = {c.phone_number for c in contacts}
    approved_actions = list(verification.approved_actions)

    source_ids: list[str] = []
    source_urls: list[str] = []
    for action in approved_actions:
        for sid in action.supporting_source_ids:
            if sid not in source_ids:
                source_ids.append(sid)
        for ref in action.source_references:
            url = ref.get("url", "")
            if url and url not in source_urls:
                source_urls.append(url)

    action_priorities = [f"{a.priority.upper()}: {a.title}" for a in approved_actions]
    clarification_questions = build_clarification_questions(
        kb=kb,
        route=route,
        verification=verification,
        extraction=extraction,
        explicit_location=explicit_location,
    )
    limitations = build_limitations(
        route=route,
        verification=verification,
        ai_analyzed=ai_analyzed,
        sensitive_id_redacted=sensitive_id_redacted,
    )

    if extraction is not None:
        # Quote matching cannot prove that a paraphrase is semantically true.
        # Use report excerpts instead of presenting Gemini's free-form summary as fact.
        # Put matched danger excerpts first, followed by directly reported mobility
        # limitations and other facts. A mobility limitation is not a diagnosis.
        mobility = re.search(
            r"\b(?:chalne mein dikkat(?: hai)?|difficulty walking|trouble walking|"
            r"cannot walk|can't walk|unable to walk)\b",
            raw_input,
            re.IGNORECASE,
        )
        quotes = [d.evidence for d in verification.verified_danger_indicators if d.evidence]
        if mobility:
            quotes.insert(0, mobility.group(0))
        quotes.extend(f.evidence for f in verification.verified_facts if f.evidence_verified_in_input)
        excerpts = list(dict.fromkeys(
            sanitize_unapproved_phone_numbers(q, raw_input, approved_numbers) for q in quotes
        ))[:5]
        summary = (
            "User-reported excerpts (not independently confirmed): "
            + " | ".join(excerpts)
            if excerpts
            else "No matching fact excerpts available. Review reported hazards and the emergency guidance."
        )[:600]
        missing_info = [
            item for item in extraction.missing_information if not _PRIVATE_DETAIL.search(item)
        ]
        uncertain_info = [
            item for item in extraction.uncertain_information if not _PRIVATE_DETAIL.search(item)
        ]
        if (
            "medical_emergency" in route.active_categories[1:]
            and "medical_distress" not in verification.confirmed_context
        ):
            uncertain_info.append("Possible additional medical concern is not established by the report.")
        detected_language = extraction.detected_language
        if (
            not explicit_location
            and not verification.location_confirmed
            and not any("location" in item.lower() for item in missing_info)
        ):
            missing_info.append("Specific city, district, or locality")
    else:
        cat_meta = kb.get_category(route.primary_category)
        cat_name = str(cat_meta["display_name"]) if cat_meta else route.primary_category
        loc_text = f" in {explicit_location}" if explicit_location else ""
        summary = (
            f"Manual fallback guidance selected for {cat_name}{loc_text}. "
            "No AI interpretation was performed; review verified general precautions below and call 112 if anyone is at risk."
        )
        missing_info = [] if explicit_location else ["Specific city, district, or locality"]
        uncertain_info = ["Exact real-time site conditions not evaluated by AI."]
        detected_language = "manual"

    if not route.is_supported:
        request_status = "limited_unsupported"
    elif not ai_analyzed:
        request_status = "manual_fallback"
    else:
        request_status = "ok"

    return AnalyzeResponse(
        schema_version=config.schema_version,
        request_status=request_status,
        analysis_mode="gemini_verified" if ai_analyzed else "manual_fallback",
        ai_analyzed=ai_analyzed,
        vertical=kb.vertical,
        category=route.primary_category,
        subcategory=route.subcategory,
        additional_categories=[
            category for category in route.active_categories[1:]
            if category != "medical_emergency" or "medical_distress" in verification.confirmed_context
        ],
        summary=summary,
        urgency=verification.urgency,
        urgency_advisory_note=(
            "Advisory urgency based on extracted risk signals and safety rules; not a "
            "professional emergency triage rating. Absence of warnings does not mean safe."
        ),
        immediate_danger=verification.immediate_danger,
        temporality=verification.temporality,
        detected_language=detected_language,
        reported_facts=list(verification.verified_facts),
        danger_indicators=list(verification.verified_danger_indicators),
        contradictions=list(verification.verified_contradictions),
        missing_information=missing_info,
        uncertain_information=uncertain_info,
        clarification_questions=clarification_questions,
        approved_actions=approved_actions,
        action_priorities=action_priorities,
        supporting_source_ids=source_ids,
        source_urls=source_urls,
        emergency_contacts=contacts,
        verification_results=verification.report,
        incident_verification_status=verification.report.overall_status,
        static_emergency_notice=STATIC_EMERGENCY_NOTICE,
        privacy_notice=PRIVACY_NOTICE,
        limitations=limitations,
        safety_screen_alert={
            "immediate_danger_suspected": safety_screen.immediate_danger_suspected,
            "minimization_contradiction_detected": safety_screen.minimization_contradiction_detected,
            "temporality_hint": safety_screen.temporality_hint,
            "screening_note": safety_screen.screening_note,
        },
    )
