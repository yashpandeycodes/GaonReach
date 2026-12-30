"""Pydantic v2 request and response schemas aligned with Phase 0B AI contracts."""

from __future__ import annotations

import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.enums import (
    DataProvenance,
    HumanVerificationStatus,
    RoadCondition,
    SeverityLevel,
    VehicleCategory,
)
from app.schemas.common import APIResponse
from app.schemas.villages import (
    LANDMARK_ID_PATTERN,
    OBSERVATION_ID_PATTERN,
    SEGMENT_ID_PATTERN,
    UTC_TS_PATTERN,
    VILLAGE_ID_PATTERN,
)

VehicleSuitability = Literal["passable", "caution", "impassable", "unknown"]
FreshnessStatus = Literal["fresh", "aging", "stale", "unknown"]


class VisionAnalysisRequest(BaseModel):
    """Canonical request for POST /api/v1/ai/vision."""

    model_config = ConfigDict(extra="forbid")

    village_id: str = Field(..., pattern=VILLAGE_ID_PATTERN)
    segment_id: str | None = Field(default=None, pattern=SEGMENT_ID_PATTERN)
    report_id: uuid.UUID | None = None
    media_id: uuid.UUID | None = None
    image_storage_path: str | None = Field(default=None, min_length=1)

    @model_validator(mode="after")
    def _require_any_reference(self) -> VisionAnalysisRequest:
        if (
            self.media_id is None
            and self.report_id is None
            and self.image_storage_path is None
        ):
            raise ValueError(
                "At least one of media_id, report_id, or image_storage_path must be provided."
            )
        return self


class VisionAnalysisResult(BaseModel):
    """Canonical vision inference output aligned with contracts/schemas/vision.schema.json."""

    model_config = ConfigDict(extra="forbid")

    analysis_id: uuid.UUID
    detected_condition: RoadCondition
    severity: SeverityLevel
    description: str = Field(..., min_length=1)
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    provenance: Literal["ai_inferred"] = "ai_inferred"
    verification_status: Literal["unverified", "pending_review"] = "pending_review"
    requires_human_verification: Literal[True] = True
    limitations: list[str] = Field(..., min_length=1)
    analyzed_at: str = Field(..., pattern=UTC_TS_PATTERN)


VisionAnalysisResponse = APIResponse[VisionAnalysisResult]


class VoiceAnalysisRequest(BaseModel):
    """Canonical request for POST /api/v1/ai/voice."""

    model_config = ConfigDict(extra="forbid")

    village_id: str = Field(..., pattern=VILLAGE_ID_PATTERN)
    report_id: uuid.UUID | None = None
    media_id: uuid.UUID | None = None
    audio_storage_path: str | None = Field(default=None, min_length=1)
    language_hint: str | None = Field(default=None, min_length=2, max_length=16)

    @model_validator(mode="after")
    def _require_any_reference(self) -> VoiceAnalysisRequest:
        if (
            self.media_id is None
            and self.report_id is None
            and self.audio_storage_path is None
        ):
            raise ValueError(
                "At least one of media_id, report_id, or audio_storage_path must be provided."
            )
        return self


class VoiceAnalysisResult(BaseModel):
    """Canonical voice extraction output aligned with contracts/schemas/voice.schema.json."""

    model_config = ConfigDict(extra="forbid")

    analysis_id: uuid.UUID
    transcript: str = Field(..., min_length=1)
    language: str = Field(..., min_length=2)
    extracted_landmark: str | None = None
    extracted_landmark_id: str | None = Field(default=None, pattern=LANDMARK_ID_PATTERN)
    extracted_issue: RoadCondition
    reported_vehicle_restriction: VehicleCategory | None = None
    time_reference: str | None = None
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    provenance: Literal["ai_inferred"] = "ai_inferred"
    verification_status: Literal["unverified", "pending_review"] = "pending_review"
    requires_human_verification: Literal[True] = True
    extraction_limitations: list[str] = Field(..., min_length=1)
    analyzed_at: str = Field(..., pattern=UTC_TS_PATTERN)


VoiceAnalysisResponse = APIResponse[VoiceAnalysisResult]


class PassabilityRequest(BaseModel):
    """Canonical request for POST /api/v1/ai/passability."""

    model_config = ConfigDict(extra="forbid")

    village_id: str = Field(..., pattern=VILLAGE_ID_PATTERN)
    segment_id: str = Field(..., pattern=SEGMENT_ID_PATTERN)
    vehicle: VehicleCategory
    observation_ids: list[str] = Field(
        default_factory=list,
        description="Optional explicit subset of OBS-xxx IDs to inspect.",
    )
    report_ids: list[uuid.UUID] = Field(default_factory=list)


class VehicleSuitabilityAssessment(BaseModel):
    """Canonical vehicle suitability assessment matching passability.schema.json."""

    model_config = ConfigDict(extra="forbid")

    segment_id: str = Field(..., pattern=SEGMENT_ID_PATTERN)
    vehicle: VehicleCategory
    suitability: VehicleSuitability
    condition: RoadCondition
    restriction_codes: list[str] = Field(default_factory=list)
    supporting_reasons: list[str] = Field(default_factory=list)
    evidence_references: list[str] = Field(default_factory=list)
    provenance: DataProvenance
    verification_status: HumanVerificationStatus
    freshness_status: FreshnessStatus
    evidence_timestamp: str | None = Field(default=None, pattern=UTC_TS_PATTERN)
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    uncertainty_notes: list[str] = Field(default_factory=list)
    disclaimer: str = Field(..., min_length=1)


PassabilityResponse = APIResponse[VehicleSuitabilityAssessment]
