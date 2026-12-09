"""Application configuration for LifeBridge AI.

All runtime configuration lives here without embedding credentials.
Secrets such as GEMINI_API_KEY are read dynamically from environment variables.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def _parse_int_env(name: str, default: int, minimum: int, maximum: int) -> int:
    """Parse an integer environment variable safely within bounded limits."""
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError:
        return default
    return max(minimum, min(maximum, value))


def _parse_float_env(name: str, default: float, minimum: float, maximum: float) -> float:
    """Parse a float environment variable safely within bounded limits."""
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        value = float(raw)
    except ValueError:
        return default
    return max(minimum, min(maximum, value))


@dataclass(frozen=True)
class AppConfig:
    """Immutable application configuration."""

    app_name: str = "LifeBridge AI"
    tagline: str = "From Chaos to Verified Action"
    schema_version: str = "1.0.0"

    # Challenge vertical configuration (provisional pending official confirmation)
    vertical_id: str = "emergency_and_disaster_response"
    vertical_name: str = "Emergency and Disaster Response"
    vertical_is_provisional: bool = True
    vertical_note: str = (
        "Provisional vertical aligned with Emergency and Disaster Response; "
        "configurable via modules/incident_categories.json."
    )

    # Pan-India geographical configuration (modular for future expansion)
    default_country: str = "IN"
    supported_countries: tuple[str, ...] = ("IN",)
    geographic_scope: str = "Pan-India (All 28 States and 8 Union Territories)"
    supported_languages: tuple[str, ...] = ("auto", "en", "hi", "hinglish")

    # Request and input size limits
    max_text_length: int = 5000
    max_request_bytes: int = 32768
    max_location_length: int = 150

    # Gemini API configuration (non-secret settings)
    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_timeout_ms: int = 15000
    gemini_max_output_tokens: int = 1400
    gemini_temperature: float = 0.1
    gemini_max_transient_retries: int = 1
    gemini_media_fallback_model: str = ""

    # Instance-local in-memory rate limiting (not globally shared across Cloud Run instances)
    rate_limit_max_requests: int = 20
    rate_limit_window_seconds: int = 60

    # Paths to curated knowledge and domain configuration
    categories_path: Path = BASE_DIR / "modules" / "incident_categories.json"
    sources_path: Path = BASE_DIR / "knowledge_base" / "sources.json"
    actions_path: Path = BASE_DIR / "knowledge_base" / "actions.json"
    contacts_path: Path = BASE_DIR / "knowledge_base" / "emergency_contacts.json"

    # Security and CORS
    cors_allowed_origin: str = ""
    trust_proxy_headers: bool = False
    debug: bool = False

    @classmethod
    def from_env(cls) -> AppConfig:
        """Build configuration from safe environment overrides."""
        model = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
        if not model or len(model) > 64:
            model = "gemini-3.5-flash-lite"

        media_fallback_model = os.environ.get("GEMINI_MEDIA_FALLBACK_MODEL", "").strip()
        if len(media_fallback_model) > 64 or media_fallback_model == model:
            media_fallback_model = ""

        cors_origin = os.environ.get("CORS_ALLOWED_ORIGIN", "").strip()
        if cors_origin == "*":
            # Never enable wildcard CORS by default or accidental configuration.
            cors_origin = ""

        trust_proxy = os.environ.get("TRUST_PROXY_HEADERS", "false").strip().lower() in {
            "1",
            "true",
            "yes",
        }

        return cls(
            max_text_length=_parse_int_env("MAX_TEXT_LENGTH", 5000, 100, 10000),
            max_request_bytes=_parse_int_env("MAX_REQUEST_BYTES", 32768, 1024, 65536),
            gemini_model=model,
            gemini_timeout_ms=_parse_int_env("GEMINI_TIMEOUT_MS", 15000, 2000, 45000),
            gemini_max_output_tokens=_parse_int_env("GEMINI_MAX_OUTPUT_TOKENS", 1400, 400, 4096),
            gemini_temperature=_parse_float_env("GEMINI_TEMPERATURE", 0.1, 0.0, 0.5),
            gemini_max_transient_retries=_parse_int_env("GEMINI_MAX_RETRIES", 1, 0, 2),
            gemini_media_fallback_model=media_fallback_model,
            rate_limit_max_requests=_parse_int_env("RATE_LIMIT_MAX_REQUESTS", 20, 5, 300),
            rate_limit_window_seconds=_parse_int_env("RATE_LIMIT_WINDOW_SECONDS", 60, 10, 600),
            cors_allowed_origin=cors_origin,
            trust_proxy_headers=trust_proxy,
            debug=False,
        )


def get_gemini_api_key() -> str | None:
    """Return GEMINI_API_KEY from the process environment without caching or logging."""
    value = os.environ.get("GEMINI_API_KEY", "").strip()
    return value if value else None


STATIC_EMERGENCY_NOTICE = (
    "LifeBridge AI is an automated decision-support aid, not a replacement for emergency "
    "services or medical professionals. It cannot contact authorities or dispatch rescue "
    "services. If anyone is in immediate danger, call India's unified emergency helpline "
    "112 immediately."
)

PRIVACY_NOTICE = (
    "Privacy notice: Do not enter Aadhaar numbers, OTPs, financial details, passwords, or "
    "unnecessary personal medical identifiers. Submitted incident text is sent to the Google "
    "Gemini API for structured extraction and is not permanently stored by LifeBridge AI."
)
