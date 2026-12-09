"""Pydantic schemas defining the API contract, Gemini extraction model, and verification output."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

UrgencyLevel = Literal["critical", "high", "medium", "low", "unknown"]
VerificationStatus = Literal[
    "Source-supported",
    "Needs confirmation",
    "Unverified",
    "Verification unavailable",
]
TemporalityStatus = Literal["current", "historical", "hypothetical", "negated", "unclear"]


class AnalyzeRequest(BaseModel):
    """Incoming request payload for POST /api/v1/analyze."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)

    input_type: Literal["text"] = "text"
    content: str = Field(..., min_length=1, max_length=10000)
    language: Literal["auto", "en", "hi", "hinglish"] = "auto"
    country: str = Field(default="IN", min_length=2, max_length=10)
    location: str | None = Field(default=None, max_length=150)

    @field_validator("country")
    @classmethod
    def normalize_country(cls, value: str) -> str:
        """Normalize country code to uppercase."""
        return value.strip().upper()

    @field_validator("location")
    @classmethod
    def clean_location(cls, value: str | None) -> str | None:
        """Normalize optional location string without storing empty strings."""
        if value is None:
            return None
        cleaned = " ".join(value.strip().split())
        return cleaned if cleaned else None


class FallbackRequest(BaseModel):
    """Incoming request payload for POST /api/v1/fallback (Gemini-free manual mode)."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    category: str = Field(..., min_length=2, max_length=64)
    subcategory: str | None = Field(default=None, max_length=64)
    location: str | None = Field(default=None, max_length=150)
    country: str = Field(default="IN", min_length=2, max_length=10)
    confirmed_conditions: list[str] = Field(default_factory=list, max_length=12)

    @field_validator("country")
    @classmethod
    def normalize_country(cls, value: str) -> str:
        """Normalize country code to uppercase."""
        return value.strip().upper()

    @field_validator("confirmed_conditions")
    @classmethod
    def clean_conditions(cls, values: list[str]) -> list[str]:
        """Sanitize manual condition flags."""
        return [v.strip().lower()[:64] for v in values if v.strip()]


class ExtractedFact(BaseModel):
    """Fact extracted by Gemini with direct evidence from the user's report."""

    model_config = ConfigDict(extra="ignore")

    name: str = Field(..., min_length=1, max_length=80)
    value: str = Field(..., min_length=1, max_length=240)
    evidence: str = Field(default="", max_length=300)


class DangerIndicator(BaseModel):
    """Identified risk signal with supporting user text evidence."""

    model_config = ConfigDict(extra="ignore")

    indicator: str = Field(..., min_length=1, max_length=120)
    severity: Literal["critical", "high", "medium", "low"] = "high"
    evidence: str = Field(default="", max_length=300)


class ContradictionFinding(BaseModel):
    """Contradiction or minimization detected in the user's report."""

    model_config = ConfigDict(extra="ignore")

    description: str = Field(..., min_length=1, max_length=300)
    user_reassurance: str = Field(default="", max_length=200)
    conflicting_danger: str = Field(default="", max_length=200)
    evidence: str = Field(default="", max_length=300)


class GeminiIncidentExtraction(BaseModel):
    """Strict structured schema expected from the Gemini extraction call."""

    model_config = ConfigDict(extra="forbid")

    category: str = Field(..., min_length=1, max_length=64)
    subcategory: str = Field(default="general", max_length=64)
    additional_categories: list[str] = Field(default_factory=list, max_length=6)
    urgency: UrgencyLevel = "unknown"
    summary: str = Field(..., min_length=1, max_length=600)
    facts: list[ExtractedFact] = Field(default_factory=list, max_length=15)
    danger_indicators: list[DangerIndicator] = Field(default_factory=list, max_length=12)
    contradictions: list[ContradictionFinding] = Field(default_factory=list, max_length=8)
    missing_information: list[str] = Field(default_factory=list, max_length=10)
    uncertain_information: list[str] = Field(default_factory=list, max_length=10)
    location_mentioned: str | None = Field(default=None, max_length=150)
    location_scope: Literal["none", "city_or_locality", "state", "pan_india", "unclear"] = "none"
    time_mentioned: str | None = Field(default=None, max_length=100)
    people_affected: str | None = Field(default=None, max_length=120)
    vulnerable_individuals: list[str] = Field(default_factory=list, max_length=8)
    temporality: TemporalityStatus = "current"
    immediate_danger: bool = False
    detected_language: str = Field(default="unknown", max_length=24)
    out_of_vertical_scope: bool = False


class EmergencyContactRecord(BaseModel):
    """Reviewed authoritative emergency contact record."""

    model_config = ConfigDict(extra="forbid")

    contact_id: str = Field(..., min_length=2, max_length=64)
    service_name: str = Field(..., min_length=2, max_length=120)
    phone_number: str = Field(..., pattern=r"^[0-9]{3,11}$")
    tel_uri: str = Field(..., pattern=r"^tel:[0-9]{3,11}$")
    service_category: str = Field(..., min_length=2, max_length=120)
    covered_services: list[str] = Field(default_factory=list)
    geographical_applicability: str = Field(..., min_length=2, max_length=120)
    country: str = Field(default="IN", min_length=2, max_length=10)
    authoritative_source_url: str = Field(..., pattern=r"^https://")
    source_organization: str = Field(..., min_length=2, max_length=160)
    review_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    verification_status: VerificationStatus = "Source-supported"
    active: bool = True


class SourceRecord(BaseModel):
    """Authoritative source document in the curated knowledge base."""

    model_config = ConfigDict(extra="forbid")

    source_id: str = Field(..., min_length=2, max_length=64)
    organization_name: str = Field(..., min_length=2, max_length=160)
    title: str = Field(..., min_length=2, max_length=200)
    url: str = Field(..., pattern=r"^https://")
    reviewed_guidance: str = Field(..., min_length=10, max_length=1200)
    geographical_region: str = Field(..., min_length=2, max_length=120)
    country: str = Field(default="IN", min_length=2, max_length=10)
    supported_action_ids: list[str] = Field(default_factory=list)
    review_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    review_expires_at: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    review_status: Literal["reviewed", "unreviewed"] = "reviewed"
    active: bool = True


class ActionRecord(BaseModel):
    """Curated, conditionally applicable action record."""

    model_config = ConfigDict(extra="forbid")

    action_id: str = Field(..., min_length=2, max_length=64)
    category: str = Field(..., min_length=2, max_length=64)
    subcategories: list[str] = Field(default_factory=list)
    title: str = Field(..., min_length=3, max_length=160)
    instructions: str = Field(..., min_length=10, max_length=800)
    priority: Literal["critical", "high", "medium", "low"] = "high"
    applicability_conditions: list[str] = Field(default_factory=list)
    required_confirmed_context: list[str] = Field(default_factory=list)
    safety_conditions: list[str] = Field(default_factory=list)
    excluded_when_conditions: list[str] = Field(default_factory=list)
    conflicts_with_categories: list[str] = Field(default_factory=list)
    requires_regional_confirmation: bool = False
    country: str = Field(default="IN", min_length=2, max_length=10)
    supporting_source_ids: list[str] = Field(..., min_length=1)
    active: bool = True


class VerifiedFactItem(BaseModel):
    """User-reported fact annotated with deterministic evidence check status."""

    name: str
    value: str
    evidence: str
    evidence_verified_in_input: bool
    provenance: Literal["user_reported_via_gemini", "user_manual_selection"]


class ApprovedActionOutput(BaseModel):
    """Action approved by the deterministic verifier for user presentation."""

    action_id: str
    category: str
    title: str
    instructions: str
    priority: Literal["critical", "high", "medium", "low"]
    priority_rank: int
    supporting_source_ids: list[str]
    source_references: list[dict[str, str]]
    verification_status: VerificationStatus
    provenance: str = "reviewed_knowledge_base"


class VerificationStageResult(BaseModel):
    """Transparent audit entry for one deterministic verification stage."""

    stage_number: int
    stage_name: str
    passed: bool
    detail: str


class VerificationReport(BaseModel):
    """Complete deterministic verification trace."""

    overall_status: VerificationStatus
    evidence_matched_count: int
    evidence_unmatched_count: int
    approved_action_count: int
    withheld_actions: list[dict[str, str]]
    stages: list[VerificationStageResult]
    independent_fact_check_disclaimer: str


class AnalyzeResponse(BaseModel):
    """Canonical structured backend response returned by LifeBridge AI."""

    schema_version: str
    request_status: Literal["ok", "limited_unsupported", "manual_fallback"]
    analysis_mode: Literal["gemini_verified", "manual_fallback"]
    ai_analyzed: bool
    vertical: dict[str, object]
    category: str
    subcategory: str
    additional_categories: list[str]
    summary: str
    urgency: UrgencyLevel
    urgency_advisory_note: str
    immediate_danger: bool
    temporality: TemporalityStatus
    detected_language: str
    reported_facts: list[VerifiedFactItem]
    danger_indicators: list[DangerIndicator]
    contradictions: list[ContradictionFinding]
    missing_information: list[str]
    uncertain_information: list[str]
    clarification_questions: list[str]
    approved_actions: list[ApprovedActionOutput]
    action_priorities: list[str]
    supporting_source_ids: list[str]
    source_urls: list[str]
    emergency_contacts: list[EmergencyContactRecord]
    verification_results: VerificationReport
    incident_verification_status: VerificationStatus
    static_emergency_notice: str
    privacy_notice: str
    limitations: list[str]
    safety_screen_alert: dict[str, object]
