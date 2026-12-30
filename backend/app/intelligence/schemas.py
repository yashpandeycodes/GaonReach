"""Shared Pydantic schemas (data contracts) for GaonReach intelligence modules.

What is a schema?
A schema is a strict blueprint for data. Using Pydantic, Python automatically
checks that every field has the right type (text, number, date, list) and
sensible value (for example, confidence must be between 0.0 and 1.0).

Core GaonReach rules enforced by these schemas:
1. AI outputs must communicate uncertainty and never guarantee a road is safe.
2. Never invent GPS coordinates when none were provided.
3. Keep raw source evidence distinct from AI-inferred predictions.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


def utc_now() -> datetime:
    """Return the current UTC timestamp (timezone-aware)."""
    return datetime.now(timezone.utc)


# ---------------------------------------------------------------------------
# Enums: fixed lists of allowed values so typos cannot slip through.
# ---------------------------------------------------------------------------


class ProcessingStatus(str, Enum):
    """Execution status of an intelligence module call."""

    SUCCESS = "success"
    PARTIAL = "partial"
    UNCERTAIN = "uncertain"
    FAILED = "failed"
    NOT_IMPLEMENTED = "not_implemented"


class RoadConditionLabel(str, Enum):
    """Standardized road condition categories."""

    NORMAL = "normal"
    POTHOLE = "pothole"
    WATERLOGGING = "waterlogging"
    MUD = "mud"
    DAMAGED_SURFACE = "damaged_surface"
    EROSION = "erosion"
    NARROW_PASSAGE = "narrow_passage"
    OBSTRUCTION = "obstruction"
    UNPAVED = "unpaved"
    UNCERTAIN = "uncertain"
    UNKNOWN = "unknown"


class SeverityLevel(str, Enum):
    """Estimated severity of a detected or reported road issue."""

    NONE = "none"
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    CRITICAL = "critical"
    UNKNOWN = "unknown"


class SourceType(str, Enum):
    """Where a piece of information originated.

    Keeping these separate ensures AI guesses are never confused with
    citizen reports, administrator reviews, or verified field inspections.
    """

    COMMUNITY_REPORTED = "community_reported"
    AI_INFERRED = "ai_inferred"
    FIELD_VERIFIED = "field_verified"
    ADMIN_REVIEWED = "admin_reviewed"
    SYSTEM_DERIVED = "system_derived"


class EvidenceFreshness(str, Enum):
    """How recent a piece of road evidence is."""

    FRESH = "fresh"
    AGING = "aging"
    STALE = "stale"
    UNKNOWN = "unknown"


class PassabilityStatus(str, Enum):
    """Vehicle-specific passability assessment.

    Note: 'suitable' means available evidence suggests the vehicle may pass
    with normal caution—it is NEVER a guarantee that the road is safe.
    """

    SUITABLE = "suitable"
    RESTRICTED = "restricted"
    UNSUITABLE = "unsuitable"
    UNKNOWN = "unknown"


class VehicleType(str, Enum):
    """Supported vehicle categories for passability checks."""

    FOOT = "foot"
    TWO_WHEELER = "two_wheeler"
    AUTO_RICKSHAW = "auto_rickshaw"
    CAR = "car"
    AMBULANCE = "ambulance"
    TRACTOR = "tractor"
    TRUCK = "truck"
    OTHER = "other"


class LanguageCode(str, Enum):
    """Language codes prioritized for citizen voice reports."""

    HI = "hi"
    EN = "en"
    HI_EN = "hi_en"
    OTHER = "other"
    UNKNOWN = "unknown"


class UncertaintyLevel(str, Enum):
    """Simple human-readable uncertainty band."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


# ---------------------------------------------------------------------------
# Shared base and helper schemas
# ---------------------------------------------------------------------------


class IntelligenceBaseModel(BaseModel):
    """Base model with clean shared Pydantic settings."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        validate_assignment=True,
    )


class GeoLocation(IntelligenceBaseModel):
    """Optional geographic coordinate supplied by an actual source.

    Do NOT populate latitude/longitude with guessed or invented values.
    """

    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    accuracy_meters: Optional[float] = Field(default=None, ge=0.0)
    source_note: Optional[str] = None


class UncertaintyInfo(IntelligenceBaseModel):
    """Explicit uncertainty notice attached to AI and derived outputs."""

    level: UncertaintyLevel = UncertaintyLevel.HIGH
    summary: str = "Insufficient evidence to be certain about current road conditions."
    requires_human_review: bool = True


class IntelligenceError(IntelligenceBaseModel):
    """Structured error detail returned instead of crashing silently."""

    code: str
    message: str
    module: str
    recoverable: bool = True


# ---------------------------------------------------------------------------
# 1. Computer Vision: image analysis request and result
# ---------------------------------------------------------------------------


class DetectedCondition(IntelligenceBaseModel):
    """A single road condition predicted from an image."""

    label: RoadConditionLabel
    confidence: float = Field(..., ge=0.0, le=1.0)
    severity: SeverityLevel = SeverityLevel.UNKNOWN
    notes: Optional[str] = None


class ImageAnalysisRequest(IntelligenceBaseModel):
    """Input for analyzing a citizen-submitted road photograph."""

    report_id: str
    image_path: Optional[str] = None
    image_url: Optional[str] = None
    captured_at: Optional[datetime] = None
    location: Optional[GeoLocation] = None
    source_type: SourceType = SourceType.COMMUNITY_REPORTED


class ImageAnalysisResult(IntelligenceBaseModel):
    """Output from the computer-vision road analysis module."""

    report_id: str
    status: ProcessingStatus
    source_type: SourceType = SourceType.AI_INFERRED
    conditions: list[DetectedCondition] = Field(default_factory=list)
    primary_condition: RoadConditionLabel = RoadConditionLabel.UNKNOWN
    overall_severity: SeverityLevel = SeverityLevel.UNKNOWN
    confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    model_name: Optional[str] = None
    timestamp: datetime = Field(default_factory=utc_now)
    reasons: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    uncertainty: UncertaintyInfo = Field(default_factory=UncertaintyInfo)
    errors: list[IntelligenceError] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# 2. Speech Intelligence: voice transcription request and result
# ---------------------------------------------------------------------------


class SpeechTranscriptionRequest(IntelligenceBaseModel):
    """Input for transcribing a citizen voice report."""

    report_id: str
    audio_path: Optional[str] = None
    audio_url: Optional[str] = None
    language_hint: LanguageCode = LanguageCode.UNKNOWN
    recorded_at: Optional[datetime] = None
    source_type: SourceType = SourceType.COMMUNITY_REPORTED


class SpeechTranscriptionResult(IntelligenceBaseModel):
    """Output from the speech-to-text module."""

    report_id: str
    status: ProcessingStatus
    source_type: SourceType = SourceType.AI_INFERRED
    transcript: Optional[str] = None
    detected_language: LanguageCode = LanguageCode.UNKNOWN
    confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    is_incomplete_or_unclear: bool = False
    model_name: Optional[str] = None
    timestamp: datetime = Field(default_factory=utc_now)
    reasons: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    uncertainty: UncertaintyInfo = Field(default_factory=UncertaintyInfo)
    errors: list[IntelligenceError] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# 3. Information Extraction: structured road-report extraction
# ---------------------------------------------------------------------------


class ReportExtractionRequest(IntelligenceBaseModel):
    """Input for extracting structured details from text/transcript."""

    report_id: str
    text: str
    language: LanguageCode = LanguageCode.UNKNOWN
    reported_at: Optional[datetime] = None
    location: Optional[GeoLocation] = None
    source_type: SourceType = SourceType.COMMUNITY_REPORTED


class ReportExtractionResult(IntelligenceBaseModel):
    """Structured facts and uncertain interpretations extracted from a report.

    Keep verified quotes/facts separate from model interpretations.
    """

    report_id: str
    status: ProcessingStatus
    source_type: SourceType = SourceType.AI_INFERRED
    original_text: Optional[str] = None
    condition_labels: list[RoadConditionLabel] = Field(default_factory=list)
    severity: SeverityLevel = SeverityLevel.UNKNOWN
    severity_description: Optional[str] = None
    landmarks: list[str] = Field(default_factory=list)
    village_name: Optional[str] = None
    time_references: list[str] = Field(default_factory=list)
    obstruction_details: Optional[str] = None
    waterlogging_or_mud_description: Optional[str] = None
    vehicle_restrictions: list[str] = Field(default_factory=list)
    extracted_facts: list[str] = Field(default_factory=list)
    uncertain_interpretations: list[str] = Field(default_factory=list)
    location: Optional[GeoLocation] = None
    confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    timestamp: datetime = Field(default_factory=utc_now)
    reasons: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    uncertainty: UncertaintyInfo = Field(default_factory=UncertaintyInfo)
    errors: list[IntelligenceError] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# 4. Vehicle Passability: explainable rule-based assessment
# ---------------------------------------------------------------------------


class VehiclePassabilityRequest(IntelligenceBaseModel):
    """Input for evaluating whether a specific vehicle may pass a road segment."""

    road_segment_id: str
    vehicle_type: VehicleType
    observed_conditions: list[RoadConditionLabel] = Field(default_factory=list)
    severity: SeverityLevel = SeverityLevel.UNKNOWN
    road_surface: Optional[str] = None
    road_width_meters: Optional[float] = Field(default=None, gt=0.0)
    water_depth_cm: Optional[float] = Field(default=None, ge=0.0)
    has_obstruction: Optional[bool] = None
    evidence_freshness: EvidenceFreshness = EvidenceFreshness.UNKNOWN
    evidence_confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    evidence_sources: list[SourceType] = Field(default_factory=list)
    has_field_verification: bool = False
    has_conflicting_evidence: bool = False
    report_age_hours: Optional[float] = Field(default=None, ge=0.0)


class VehiclePassabilityResult(IntelligenceBaseModel):
    """Explainable passability assessment for one vehicle category.

    Never claim a road is guaranteed safe based solely on AI predictions.
    """

    road_segment_id: str
    vehicle_type: VehicleType
    status: ProcessingStatus
    passability: PassabilityStatus = PassabilityStatus.UNKNOWN
    source_type: SourceType = SourceType.SYSTEM_DERIVED
    profile_name: Optional[str] = None
    confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    timestamp: datetime = Field(default_factory=utc_now)
    reasons: list[str] = Field(default_factory=list)
    evidence_used: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(
        default_factory=lambda: [
            "Assessment is informational only and does not guarantee safe passage."
        ]
    )
    uncertainty: UncertaintyInfo = Field(default_factory=UncertaintyInfo)
    errors: list[IntelligenceError] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# 5. Evidence Intelligence: confidence, freshness, conflict & duplication
# ---------------------------------------------------------------------------


class EvidenceItem(IntelligenceBaseModel):
    """A single piece of road evidence with explicit provenance."""

    evidence_id: str
    report_id: Optional[str] = None
    source_type: SourceType
    observed_at: Optional[datetime] = None
    condition_labels: list[RoadConditionLabel] = Field(default_factory=list)
    severity: SeverityLevel = SeverityLevel.UNKNOWN
    confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    content_fingerprint: Optional[str] = None


class EvidenceAssessmentRequest(IntelligenceBaseModel):
    """Input for evaluating multiple evidence items on a road segment."""

    road_segment_id: str
    items: list[EvidenceItem] = Field(default_factory=list)
    reference_time: datetime = Field(default_factory=utc_now)


class EvidenceAssessmentResult(IntelligenceBaseModel):
    """Aggregated freshness, quality, conflict, and duplication summary."""

    road_segment_id: str
    status: ProcessingStatus
    source_type: SourceType = SourceType.SYSTEM_DERIVED
    freshness: EvidenceFreshness = EvidenceFreshness.UNKNOWN
    evidence_quality: str = "unknown"
    confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    verification_status: str = "unverified"
    is_verified: bool = False
    community_report_count: int = Field(default=0, ge=0)
    ai_inferred_count: int = Field(default=0, ge=0)
    field_verified_count: int = Field(default=0, ge=0)
    admin_reviewed_count: int = Field(default=0, ge=0)
    duplicate_count: int = Field(default=0, ge=0)
    has_possible_duplicates: bool = False
    duplicate_evidence_ids: list[str] = Field(default_factory=list)
    independent_source_count: int = Field(default=0, ge=0)
    has_conflict: bool = False
    conflict_details: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    review_recommended: bool = True
    timestamp: datetime = Field(default_factory=utc_now)
    reasons: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    uncertainty: UncertaintyInfo = Field(default_factory=UncertaintyInfo)
    errors: list[IntelligenceError] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# 6. Combined Intelligence Result
# ---------------------------------------------------------------------------


class CombinedIntelligenceResult(IntelligenceBaseModel):
    """Unified output combining all available intelligence steps for a report."""

    report_id: str
    road_segment_id: Optional[str] = None
    status: ProcessingStatus
    source_type: SourceType = SourceType.SYSTEM_DERIVED
    location: Optional[GeoLocation] = None
    image_analysis: Optional[ImageAnalysisResult] = None
    speech_transcription: Optional[SpeechTranscriptionResult] = None
    report_extraction: Optional[ReportExtractionResult] = None
    passability_assessments: list[VehiclePassabilityResult] = Field(
        default_factory=list
    )
    evidence_assessment: Optional[EvidenceAssessmentResult] = None
    confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    timestamp: datetime = Field(default_factory=utc_now)
    reasons: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    uncertainty: UncertaintyInfo = Field(default_factory=UncertaintyInfo)
    errors: list[IntelligenceError] = Field(default_factory=list)
