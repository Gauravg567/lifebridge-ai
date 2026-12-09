"""Application orchestration pipeline for AI-assisted and manual fallback analysis."""

from __future__ import annotations

import datetime as dt

from config import AppConfig
from schemas import AnalyzeResponse, FallbackRequest
from services.action_generator import assemble_analysis_response
from services.domain_router import DomainRouteResult, route_incident
from services.gemini_service import GeminiService
from services.input_validator import ValidatedTextInput
from services.knowledge_service import KnowledgeBase
from services.safety_screen import SafetyScreenResult, run_safety_screen
from services.verifier import verify_incident


class IncidentAnalyzer:
    """Coordinates validation, screening, Gemini extraction, routing, and verification."""

    def __init__(
        self,
        config: AppConfig,
        kb: KnowledgeBase,
        gemini_service: GeminiService,
    ) -> None:
        self._config = config
        self._kb = kb
        self._gemini = gemini_service

    def analyze_text(
        self,
        validated: ValidatedTextInput,
        today: dt.date | None = None,
    ) -> AnalyzeResponse:
        """Execute full Gemini-powered analysis and deterministic verification."""
        safety_screen = run_safety_screen(validated.raw_text)

        extraction = self._gemini.extract_incident(
            report_text=validated.sanitized_text,
            language=validated.language,
            location=validated.location,
        )

        route = route_incident(
            kb=self._kb,
            raw_category=extraction.category,
            raw_subcategory=extraction.subcategory,
            additional_categories=extraction.additional_categories,
            safety_screen_categories=safety_screen.matched_categories,
            out_of_vertical_scope=extraction.out_of_vertical_scope,
        )

        verification = verify_incident(
            kb=self._kb,
            route=route,
            safety_screen=safety_screen,
            raw_input=validated.raw_text,
            extraction=extraction,
            explicit_location=validated.location,
            country=validated.country,
            today=today,
        )

        return assemble_analysis_response(
            config=self._config,
            kb=self._kb,
            route=route,
            safety_screen=safety_screen,
            verification=verification,
            raw_input=validated.raw_text,
            extraction=extraction,
            explicit_location=validated.location,
            country=validated.country,
            ai_analyzed=True,
            sensitive_id_redacted=validated.sensitive_id_redacted,
        )

    def analyze_manual_fallback(
        self,
        fallback_req: FallbackRequest,
        today: dt.date | None = None,
    ) -> AnalyzeResponse:
        """Execute deterministic verification and reviewed guidance without Gemini."""
        cat_id = fallback_req.category.strip().lower()
        is_supported = cat_id in self._kb.categories_by_id
        route = DomainRouteResult(
            primary_category=cat_id if is_supported else "unsupported",
            subcategory=fallback_req.subcategory or "general",
            active_categories=(cat_id,) if is_supported else (),
            is_supported=is_supported,
            routing_reason=(
                f"Manual fallback selected reviewed category '{cat_id}'."
                if is_supported
                else f"Category '{cat_id}' is not in reviewed emergency categories."
            ),
        )
        safety_screen = SafetyScreenResult(
            immediate_danger_suspected=is_supported,
            matched_categories=(cat_id,) if is_supported else (),
            matched_signals=(),
            minimization_contradiction_detected=False,
            reassurance_quote=None,
            contradiction_reason=None,
            temporality_hint="current",
            screening_note="Manual emergency fallback mode active without AI screening.",
        )

        verification = verify_incident(
            kb=self._kb,
            route=route,
            safety_screen=safety_screen,
            raw_input="",
            extraction=None,
            explicit_location=fallback_req.location,
            country=fallback_req.country,
            manual_conditions=fallback_req.confirmed_conditions,
            today=today,
        )

        return assemble_analysis_response(
            config=self._config,
            kb=self._kb,
            route=route,
            safety_screen=safety_screen,
            verification=verification,
            raw_input="",
            extraction=None,
            explicit_location=fallback_req.location,
            country=fallback_req.country,
            ai_analyzed=False,
            sensitive_id_redacted=False,
        )
