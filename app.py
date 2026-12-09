"""Flask application factory and versioned REST API for LifeBridge AI."""

from __future__ import annotations

import json
import logging
import threading
import time
from collections import deque
from urllib.parse import urlparse

from flask import Flask, Response, jsonify, render_template, request

from config import PRIVACY_NOTICE, STATIC_EMERGENCY_NOTICE, AppConfig
from services.analyzer import IncidentAnalyzer
from services.gemini_service import GeminiService, GeminiServiceError
from services.input_validator import (
    InputValidationError,
    parse_json_request,
    validate_analyze_payload,
    validate_fallback_payload,
)
from services.knowledge_service import KnowledgeBase, load_knowledge_base
from services.media_bundle import (
    MAX_BUNDLE_REQUEST_BYTES,
    analyze_media_bundle,
    conditional_media_guidance,
    media_intelligence,
    validate_attachments,
)
from services.media_input import MAX_MEDIA_BYTES, normalize_media_type, validate_media
from services.media_service import extract_media_draft
from services.safety_screen import run_safety_screen

logger = logging.getLogger("lifebridge")
if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
    logger.addHandler(handler)
logger.setLevel(logging.INFO)


class _InMemoryRateLimiter:
    """Thread-safe, instance-local sliding-window rate limiter.

    Note: In multi-instance deployments such as Google Cloud Run, rate limits are
    enforced per container instance rather than globally across all instances.
    """

    def __init__(self, max_requests: int, window_seconds: int, max_clients: int = 2048) -> None:
        self._max_requests = max_requests
        self._window_seconds = window_seconds
        self._max_clients = max_clients
        self._buckets: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def allow(self, client_key: str, now: float | None = None) -> tuple[bool, int]:
        """Return (allowed, retry_after_seconds) for a client identifier."""
        current = now if now is not None else time.monotonic()
        cutoff = current - self._window_seconds

        with self._lock:
            if len(self._buckets) >= self._max_clients and client_key not in self._buckets:
                # Evict stale buckets first to keep memory strictly bounded
                stale_keys = [
                    k for k, dq in self._buckets.items() if not dq or dq[-1] <= cutoff
                ]
                for stale in stale_keys:
                    del self._buckets[stale]
                if len(self._buckets) >= self._max_clients:
                    oldest_key = next(iter(self._buckets))
                    del self._buckets[oldest_key]

            bucket = self._buckets.setdefault(client_key, deque())
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= self._max_requests:
                retry_after = max(1, int(self._window_seconds - (current - bucket[0])) + 1)
                return False, retry_after

            bucket.append(current)
            return True, 0


def _escape_json_for_html_script(payload: dict[str, object]) -> str:
    """Serialize JSON safely for embedding inside a non-executable JSON script tag."""
    dumped = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    return dumped.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def _extract_client_ip(config: AppConfig) -> str:
    """Determine client IP safely without trusting spoofable headers unless enabled."""
    if config.trust_proxy_headers:
        forwarded = request.headers.get("X-Forwarded-For", "")
        if forwarded:
            parts = [p.strip() for p in forwarded.split(",") if p.strip()]
            if parts:
                return parts[-1][:64]
    return (request.remote_addr or "unknown")[:64]


def _is_origin_allowed(config: AppConfig) -> bool:
    """Verify Origin header for browser state-changing requests."""
    origin = request.headers.get("Origin", "").strip()
    if not origin:
        return True

    parsed_origin = urlparse(origin)
    parsed_host = urlparse(request.host_url)
    same_origin = (
        parsed_origin.scheme in {"http", "https"}
        and parsed_origin.netloc.lower() == parsed_host.netloc.lower()
    )
    if same_origin:
        return True

    return bool(config.cors_allowed_origin and origin == config.cors_allowed_origin)


def _error_response(
    config: AppConfig,
    code: str,
    message: str,
    status_code: int,
    extra: dict[str, object] | None = None,
) -> tuple[Response, int]:
    """Build a consistent, non-leaking JSON error payload."""
    body: dict[str, object] = {
        "schema_version": config.schema_version,
        "request_status": "error",
        "error": {
            "code": code,
            "message": message,
        },
        "static_emergency_notice": STATIC_EMERGENCY_NOTICE,
    }
    if extra:
        body.update(extra)
    return jsonify(body), status_code


def create_app(
    config: AppConfig | None = None,
    kb: KnowledgeBase | None = None,
    analyzer: IncidentAnalyzer | None = None,
) -> Flask:
    """Create and configure the LifeBridge AI Flask application."""
    cfg = config or AppConfig.from_env()
    knowledge_base = kb or load_knowledge_base(cfg)
    gemini_svc = GeminiService(cfg)
    incident_analyzer = analyzer or IncidentAnalyzer(cfg, knowledge_base, gemini_svc)
    rate_limiter = _InMemoryRateLimiter(
        max_requests=cfg.rate_limit_max_requests,
        window_seconds=cfg.rate_limit_window_seconds,
    )

    media_limiter = _InMemoryRateLimiter(max_requests=4, window_seconds=60)

    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.config["DEBUG"] = False
    app.config["TESTING"] = False
    app.config["MAX_CONTENT_LENGTH"] = cfg.max_request_bytes + 4096
    app.config["JSON_SORT_KEYS"] = False

    contacts_dump = [c.model_dump() for c in knowledge_base.get_emergency_contacts(cfg.default_country)]
    categories_summary = [
        {
            "category_id": c["category_id"],
            "display_name": c["display_name"],
            "description": c["description"],
            "manual_fallback_enabled": c.get("manual_fallback_enabled", True),
            "manual_condition_options": c.get("manual_condition_options", []),
            "clarification_prompts": c.get("clarification_prompts", []),
        }
        for c in knowledge_base.categories
    ]
    bootstrap_payload: dict[str, object] = {
        "schema_version": cfg.schema_version,
        "vertical": knowledge_base.vertical,
        "geographic_scope": cfg.geographic_scope,
        "emergency_contacts": contacts_dump,
        "categories": categories_summary,
        "fallback_actions": knowledge_base.build_fallback_preview(cfg.default_country),
        "static_emergency_notice": STATIC_EMERGENCY_NOTICE,
        "privacy_notice": PRIVACY_NOTICE,
        "max_text_length": cfg.max_text_length,
    }
    bootstrap_json_escaped = _escape_json_for_html_script(bootstrap_payload)

    @app.after_request
    def apply_security_headers(response: Response) -> Response:
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self'; "
            "style-src 'self'; "
            "img-src 'self' data: blob:; "
            "media-src 'self' blob:; "
            "font-src 'self'; "
            "connect-src 'self'; "
            "object-src 'none'; "
            "base-uri 'self'; "
            "form-action 'self'; "
            "frame-ancestors 'none'"
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = (
            "geolocation=(), microphone=(), camera=(), interest-cohort=()"
        )
        response.headers["Cross-Origin-Opener-Policy"] = "same-origin"

        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, private"
            response.headers["Pragma"] = "no-cache"
            if cfg.cors_allowed_origin:
                origin = request.headers.get("Origin", "").strip()
                if origin == cfg.cors_allowed_origin:
                    response.headers["Access-Control-Allow-Origin"] = cfg.cors_allowed_origin
                    response.headers["Vary"] = "Origin"

        return response

    @app.get("/")
    def index() -> str:
        return render_template(
            "index.html",
            app_name=cfg.app_name,
            tagline=cfg.tagline,
            vertical=knowledge_base.vertical,
            geographic_scope=cfg.geographic_scope,
            contacts=contacts_dump,
            categories=categories_summary,
            static_emergency_notice=STATIC_EMERGENCY_NOTICE,
            privacy_notice=PRIVACY_NOTICE,
            max_text_length=cfg.max_text_length,
            bootstrap_json=bootstrap_json_escaped,
        )

    @app.get("/health")
    def health() -> tuple[Response, int]:
        return (
            jsonify(
                {
                    "status": "ok",
                    "service": cfg.app_name,
                    "schema_version": cfg.schema_version,
                }
            ),
            200,
        )

    @app.get("/api/v1/domains")
    def get_domains() -> tuple[Response, int]:
        return (
            jsonify(
                {
                    "schema_version": cfg.schema_version,
                    "vertical": knowledge_base.vertical,
                    "geographic_scope": cfg.geographic_scope,
                    "supported_countries": list(cfg.supported_countries),
                    "supported_languages": list(cfg.supported_languages),
                    "categories": categories_summary,
                    "emergency_contacts": contacts_dump,
                    "static_emergency_notice": STATIC_EMERGENCY_NOTICE,
                }
            ),
            200,
        )

    @app.post("/api/v1/media-draft")
    def media_draft() -> tuple[Response, int]:
        if not _is_origin_allowed(cfg):
            return _error_response(cfg, "FORBIDDEN_ORIGIN", "Origin not allowed.", 403)
        # Flask 3.1 supports a per-request limit. Keep the original JSON limits intact.
        request.max_content_length = MAX_MEDIA_BYTES
        if request.headers.get("X-Media-Consent") != "yes":
            return _error_response(cfg, "CONSENT_REQUIRED", "Confirm permission to send the media to Gemini.", 400)
        try:
            mime = normalize_media_type(request.content_type)
            data = request.get_data(cache=False)
            mime = validate_media(data, mime)
        except InputValidationError as exc:
            return _error_response(cfg, exc.code, exc.message, exc.status_code)
        client_key = _extract_client_ip(cfg)
        allowed, retry_after = media_limiter.allow(client_key)
        if not allowed:
            response, status = _error_response(cfg, "RATE_LIMITED", "Media limit reached. Use text or manual guidance.", 429)
            response.headers["Retry-After"] = str(retry_after)
            return response, status
        try:
            draft = extract_media_draft(cfg, data, mime)
        except GeminiServiceError as exc:
            logger.warning("media_draft_failed code=%s", exc.code)
            return _error_response(cfg, exc.code, exc.user_message, exc.http_status)
        return jsonify({"request_status": "media_draft", "requires_user_review": True, **draft.model_dump()}), 200

    @app.post("/api/v1/media-bundle")
    def media_bundle() -> tuple[Response, int]:
        if not _is_origin_allowed(cfg):
            return _error_response(cfg, "FORBIDDEN_ORIGIN", "Origin not allowed.", 403)
        request.max_content_length = MAX_BUNDLE_REQUEST_BYTES
        request.max_form_memory_size = 262144
        request.max_form_parts = 8
        if request.headers.get("X-Media-Consent") != "yes":
            return _error_response(cfg, "CONSENT_REQUIRED", "Confirm permission to send attachments to Gemini.", 400)
        if request.mimetype != "multipart/form-data":
            return _error_response(cfg, "UNSUPPORTED_MEDIA_TYPE", "Use multipart attachments.", 415)
        try:
            if set(request.files) != {"attachments"} or set(request.form) - {"content"}:
                raise InputValidationError("INVALID_INPUT", "Unexpected attachment field.", 400)
            text_values = request.form.getlist("content")
            if len(text_values) > 1:
                raise InputValidationError("INVALID_INPUT", "Duplicate report field.", 400)
            text = text_values[0].strip() if text_values else ""
            if text:
                text = validate_analyze_payload({"content": text}, cfg).sanitized_text
            uploads = request.files.getlist("attachments")
            if not 1 <= len(uploads) <= 3:
                raise InputValidationError("ATTACHMENT_COUNT", "Attach one to three files.", 400)
            files = validate_attachments([
                (upload.filename or "", upload.stream.read(3_000_001)) for upload in uploads
            ])
        except InputValidationError as exc:
            return _error_response(cfg, exc.code, exc.message, exc.status_code)
        allowed, retry_after = media_limiter.allow(_extract_client_ip(cfg))
        if not allowed:
            resp, status = _error_response(cfg, "RATE_LIMITED", "Media limit reached. Use text or manual guidance.", 429)
            resp.headers["Retry-After"] = str(retry_after)
            return resp, status
        try:
            result = analyze_media_bundle(cfg, files, text)
        except GeminiServiceError as exc:
            logger.warning("media_bundle_failed code=%s", exc.code)
            return _error_response(cfg, exc.code, exc.user_message, exc.http_status)
        intelligence = media_intelligence(result)
        precautions = (
            conditional_media_guidance(knowledge_base, result.possible_category)
            if intelligence["relevant_attachments"] else []
        )
        return jsonify({
            "request_status": "media_analysis",
            **result.model_dump(),
            "relevant_attachments": intelligence["relevant_attachments"],
            "questions": intelligence["questions"],
            "conditional_guidance": precautions + intelligence["extra_precautions"],
        }), 200

    @app.post("/api/v1/analyze")
    def analyze() -> tuple[Response, int]:
        started = time.monotonic()
        if not _is_origin_allowed(cfg):
            return _error_response(cfg, "FORBIDDEN_ORIGIN", "Origin not allowed.", 403)

        allowed, retry_after = rate_limiter.allow(_extract_client_ip(cfg))
        if not allowed:
            resp, code = _error_response(
                cfg,
                "RATE_LIMITED",
                "Too many analysis requests. Please wait briefly or use emergency 112 and manual fallback below.",
                429,
                extra={
                    "emergency_contacts": contacts_dump,
                    "manual_fallback_available": True,
                },
            )
            resp.headers["Retry-After"] = str(retry_after)
            return resp, code

        try:
            raw_json = parse_json_request(
                request.get_data(cache=False),
                request.headers.get("Content-Type"),
                cfg,
            )
            validated = validate_analyze_payload(raw_json, cfg)
        except InputValidationError as exc:
            logger.info("analyze_validation_failed code=%s status=%d", exc.code, exc.status_code)
            return _error_response(
                cfg,
                exc.code,
                exc.message,
                exc.status_code,
                extra={"emergency_contacts": contacts_dump},
            )

        try:
            result = incident_analyzer.analyze_text(validated)
        except GeminiServiceError as exc:
            # Never log raw user input or API keys; provide immediate deterministic screening & fallback
            screen = run_safety_screen(validated.raw_text)
            elapsed_ms = int((time.monotonic() - started) * 1000)
            logger.warning(
                "analyze_gemini_degraded code=%s status=%d latency_ms=%d",
                exc.code,
                exc.http_status,
                elapsed_ms,
            )
            return (
                jsonify(
                    {
                        "schema_version": cfg.schema_version,
                        "request_status": "degraded_ai_unavailable",
                        "ai_analyzed": False,
                        "error": {
                            "code": exc.code,
                            "message": exc.user_message,
                        },
                        "manual_fallback_available": True,
                        "available_categories": categories_summary,
                        "emergency_contacts": contacts_dump,
                        "static_emergency_notice": STATIC_EMERGENCY_NOTICE,
                        "privacy_notice": PRIVACY_NOTICE,
                        "safety_screen_alert": {
                            "immediate_danger_suspected": screen.immediate_danger_suspected,
                            "matched_categories": list(screen.matched_categories),
                            "minimization_contradiction_detected": screen.minimization_contradiction_detected,
                            "temporality_hint": screen.temporality_hint,
                            "screening_note": screen.screening_note,
                        },
                    }
                ),
                exc.http_status,
            )
        except (ValueError, TypeError, KeyError, RuntimeError, OSError) as exc:
            elapsed_ms = int((time.monotonic() - started) * 1000)
            logger.error(
                "analyze_unexpected_failure exc_type=%s latency_ms=%d",
                type(exc).__name__,
                elapsed_ms,
            )
            return _error_response(
                cfg,
                "INTERNAL_ERROR",
                "Analysis could not be completed. Use emergency helpline 112 or manual fallback below.",
                500,
                extra={
                    "manual_fallback_available": True,
                    "emergency_contacts": contacts_dump,
                },
            )

        elapsed_ms = int((time.monotonic() - started) * 1000)
        logger.info(
            "analyze_success category=%s verification=%s latency_ms=%d",
            result.category,
            result.incident_verification_status,
            elapsed_ms,
        )
        return jsonify(result.model_dump()), 200

    @app.post("/api/v1/fallback")
    def manual_fallback() -> tuple[Response, int]:
        if not _is_origin_allowed(cfg):
            return _error_response(cfg, "FORBIDDEN_ORIGIN", "Origin not allowed.", 403)

        allowed, retry_after = rate_limiter.allow(_extract_client_ip(cfg))
        if not allowed:
            resp, code = _error_response(
                cfg,
                "RATE_LIMITED",
                "Too many requests. Please wait briefly or call 112 directly.",
                429,
                extra={"emergency_contacts": contacts_dump},
            )
            resp.headers["Retry-After"] = str(retry_after)
            return resp, code

        try:
            raw_json = parse_json_request(
                request.get_data(cache=False),
                request.headers.get("Content-Type"),
                cfg,
            )
            fallback_req = validate_fallback_payload(raw_json, cfg)
        except InputValidationError as exc:
            return _error_response(
                cfg,
                exc.code,
                exc.message,
                exc.status_code,
                extra={"emergency_contacts": contacts_dump},
            )

        if fallback_req.category.strip().lower() not in knowledge_base.categories_by_id:
            return _error_response(
                cfg,
                "UNKNOWN_CATEGORY",
                "Selected incident category is not in the reviewed knowledge base.",
                400,
                extra={
                    "available_categories": categories_summary,
                    "emergency_contacts": contacts_dump,
                },
            )

        result = incident_analyzer.analyze_manual_fallback(fallback_req)
        logger.info(
            "fallback_success category=%s verification=%s",
            result.category,
            result.incident_verification_status,
        )
        return jsonify(result.model_dump()), 200

    @app.errorhandler(404)
    def handle_404(_err: Exception) -> tuple[Response, int]:
        if request.path.startswith("/api/"):
            return _error_response(cfg, "NOT_FOUND", "Endpoint not found.", 404)
        return Response("Not Found", status=404, mimetype="text/plain")

    @app.errorhandler(405)
    def handle_405(_err: Exception) -> tuple[Response, int]:
        return _error_response(cfg, "METHOD_NOT_ALLOWED", "HTTP method not allowed.", 405)

    @app.errorhandler(413)
    def handle_413(_err: Exception) -> tuple[Response, int]:
        return _error_response(
            cfg,
            "PAYLOAD_TOO_LARGE",
            ("Media request exceeds the upload limit." if request.path in {"/api/v1/media-draft", "/api/v1/media-bundle"}
             else f"Request body exceeds maximum size of {cfg.max_request_bytes} bytes."),
            413,
        )

    @app.errorhandler(500)
    def handle_500(_err: Exception) -> tuple[Response, int]:
        return _error_response(
            cfg,
            "INTERNAL_ERROR",
            "An unexpected error occurred. Call 112 for immediate emergencies.",
            500,
            extra={"emergency_contacts": contacts_dump},
        )

    return app


app = create_app()

if __name__ == "__main__":
    import os

    host = os.environ.get("FLASK_HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "8080"))
    app.run(host=host, port=port, debug=False)
