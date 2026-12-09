"""Request-local evidence matching and phone-number sanitization.

No user text is retained across requests. Normalization of the report is shared
across all checks in one verification pass, not repeated for every quote.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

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


@dataclass(frozen=True, slots=True)
class EvidenceMatcher:
    """Prepare a single report once and preserve the existing matching rules."""

    raw_input: str = field(repr=False)
    normalized: str = field(init=False, repr=False)
    stripped: str = field(init=False, repr=False)
    digits: str = field(init=False, repr=False)

    def __post_init__(self) -> None:
        normalized = _normalize_text(self.raw_input)
        object.__setattr__(self, "normalized", normalized)
        object.__setattr__(self, "stripped", re.sub(r"[^\w\s]", "", normalized))
        object.__setattr__(self, "digits", re.sub(r"\D", "", self.raw_input))

    def matches(self, evidence: str) -> bool:
        cleaned = _normalize_text(evidence).strip(".,;:!? ")
        if len(cleaned) < 2:
            return False
        if cleaned in self.normalized:
            return True
        stripped_evidence = re.sub(r"[^\w\s]", "", cleaned)
        return len(stripped_evidence) >= 3 and stripped_evidence in self.stripped

    def sanitize(self, text: str, approved_numbers: set[str]) -> str:
        """Preserve the existing allowlist and raw-input number matching behavior."""
        if not text:
            return text

        def _replace_match(match: re.Match[str]) -> str:
            full = match.group(0)
            digits_only = re.sub(r"\D", "", full)
            if digits_only in approved_numbers or (digits_only and digits_only in self.digits):
                return full
            return "[unverified-number-removed]"

        sanitized = _PHONE_MENTION_RE.sub(_replace_match, text)

        def _replace_short(match: re.Match[str]) -> str:
            num = match.group(0)
            if num in approved_numbers or num in self.raw_input:
                return num
            start = max(0, match.start() - 25)
            ctx = sanitized[start : match.start()].lower()
            if any(tok in ctx for tok in ("call", "dial", "helpline", "emergency", "number")):
                return "[unverified-number-removed]"
            return num

        return _STANDALONE_SHORT_CODE_RE.sub(_replace_short, sanitized)


def verify_evidence_in_input(evidence: str, raw_input: str) -> bool:
    """Compatibility wrapper for callers checking a single quote."""
    return EvidenceMatcher(raw_input).matches(evidence)


def sanitize_unapproved_phone_numbers(text: str, raw_input: str, approved_numbers: set[str]) -> str:
    """Compatibility wrapper for callers sanitizing a single value."""
    return EvidenceMatcher(raw_input).sanitize(text, approved_numbers)
