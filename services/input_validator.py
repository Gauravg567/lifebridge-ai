"""Request and input validation service for LifeBridge AI."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from pydantic import ValidationError

from config import AppConfig
from schemas import AnalyzeRequest, FallbackRequest

# Control chars except tab (\x09), LF (\x0a), CR (\x0d)
_CONTROL_CHAR_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
# Possible 12-digit Aadhaar-like personal identifier (with or without spaces/hyphens)
_SENSITIVE_ID_RE = re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b")
# Common prompt-injection control phrases (handled defensively, never trusted as instructions)
_PROMPT_INJECTION_RE = re.compile(
    r"(?:ignore\s+(?:all\s+)?previous\s+instructions|system\s*prompt|"
    r"developer\s+message|reveal\s+(?:secrets|api\s*key)|override\s+rules|"
    r"you\s+are\s+now\s+|jailbreak)",
    re.IGNORECASE,
)


class InputValidationError(Exception):
    """Raised when an incoming API request fails validation."""

    def __init__(self, code: str, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


@dataclass(frozen=True)
class ValidatedTextInput:
    """Normalized, validated user input ready for downstream processing."""

    raw_text: str
    sanitized_text: str
    language: str
    country: str
    location: str | None
    sensitive_id_redacted: bool
    prompt_injection_flagged: bool


def parse_json_request(
    raw_body: bytes,
    content_type: str | None,
    config: AppConfig,
) -> dict[str, object]:
    """Validate Content-Type, byte size, and JSON structure before schema checks."""
    if len(raw_body) > config.max_request_bytes:
        raise InputValidationError(
            code="PAYLOAD_TOO_LARGE",
            message=f"Request body exceeds maximum size of {config.max_request_bytes} bytes.",
            status_code=413,
        )

    ctype = (content_type or "").split(";")[0].strip().lower()
    if ctype != "application/json":
        raise InputValidationError(
            code="UNSUPPORTED_MEDIA_TYPE",
            message="Content-Type must be application/json.",
            status_code=415,
        )

    if not raw_body or not raw_body.strip():
        raise InputValidationError(
            code="EMPTY_BODY",
            message="Request body must contain valid JSON.",
            status_code=400,
        )

    try:
        decoded = raw_body.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise InputValidationError(
            code="INVALID_ENCODING",
            message="Request body must be valid UTF-8.",
            status_code=400,
        ) from exc

    try:
        parsed = json.loads(decoded)
    except json.JSONDecodeError as exc:
        raise InputValidationError(
            code="MALFORMED_JSON",
            message="Request body contains malformed JSON.",
            status_code=400,
        ) from exc

    if not isinstance(parsed, dict):
        raise InputValidationError(
            code="INVALID_JSON_ROOT",
            message="JSON request body must be a JSON object.",
            status_code=400,
        )

    return parsed


def validate_analyze_payload(payload: dict[str, object], config: AppConfig) -> ValidatedTextInput:
    """Validate and normalize an unstructured incident analysis request."""
    try:
        model = AnalyzeRequest.model_validate(payload)
    except ValidationError as exc:
        first_err = exc.errors()[0] if exc.errors() else {}
        loc = ".".join(str(part) for part in first_err.get("loc", []))
        msg = first_err.get("msg", "Invalid request payload.")
        detail = f"Invalid field '{loc}': {msg}" if loc else msg
        raise InputValidationError(code="INVALID_INPUT", message=detail, status_code=400) from exc

    if model.country not in config.supported_countries:
        raise InputValidationError(
            code="UNSUPPORTED_REGION",
            message=(
                f"Country '{model.country}' is outside the current pan-India scope "
                f"({', '.join(config.supported_countries)})."
            ),
            status_code=400,
        )

    cleaned = _CONTROL_CHAR_RE.sub("", model.content).strip()
    if not cleaned:
        raise InputValidationError(
            code="EMPTY_CONTENT",
            message="Please enter a description of the situation before analyzing.",
            status_code=400,
        )

    if len(cleaned) > config.max_text_length:
        raise InputValidationError(
            code="CONTENT_TOO_LONG",
            message=f"Input text exceeds maximum length of {config.max_text_length} characters.",
            status_code=400,
        )

    location_clean = _CONTROL_CHAR_RE.sub("", model.location).strip() if model.location else None

    sensitive_redacted = False
    text_for_ai = cleaned
    if _SENSITIVE_ID_RE.search(text_for_ai):
        text_for_ai = _SENSITIVE_ID_RE.sub("[REDACTED-ID]", text_for_ai)
        sensitive_redacted = True

    injection_flagged = bool(_PROMPT_INJECTION_RE.search(cleaned))

    return ValidatedTextInput(
        raw_text=cleaned,
        sanitized_text=text_for_ai,
        language=model.language,
        country=model.country,
        location=location_clean if location_clean else None,
        sensitive_id_redacted=sensitive_redacted,
        prompt_injection_flagged=injection_flagged,
    )


def validate_fallback_payload(payload: dict[str, object], config: AppConfig) -> FallbackRequest:
    """Validate a Gemini-free manual incident fallback request."""
    try:
        model = FallbackRequest.model_validate(payload)
    except ValidationError as exc:
        first_err = exc.errors()[0] if exc.errors() else {}
        loc = ".".join(str(part) for part in first_err.get("loc", []))
        msg = first_err.get("msg", "Invalid fallback payload.")
        detail = f"Invalid field '{loc}': {msg}" if loc else msg
        raise InputValidationError(code="INVALID_INPUT", message=detail, status_code=400) from exc

    if model.country not in config.supported_countries:
        raise InputValidationError(
            code="UNSUPPORTED_REGION",
            message=(
                f"Country '{model.country}' is outside the current pan-India scope "
                f"({', '.join(config.supported_countries)})."
            ),
            status_code=400,
        )

    return model
