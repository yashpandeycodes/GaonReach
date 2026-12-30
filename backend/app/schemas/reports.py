"""Pydantic v2 request and response schemas aligned with Phase 0B media and report contracts."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.enums import (
    AIAnalysisStatus,
    HumanVerificationStatus,
    MediaAttachmentStatus,
    MediaKind,
    ReportWorkflowStatus,
    RoadCondition,
    SeverityLevel,
)
from app.schemas.common import APIResponse, PaginationMeta
from app.schemas.villages import (
    GeoJSONPoint,
    LANDMARK_ID_PATTERN,
    SEGMENT_ID_PATTERN,
    UTC_TS_PATTERN,
    VILLAGE_ID_PATTERN,
)

MAX_MEDIA_SIZE_BYTES = 10_485_760

SupportedMediaMime = Literal[
    "image/jpeg",
    "image/png",
    "image/webp",
    "audio/wav",
    "audio/mpeg",
    "audio/ogg",
    "audio/mp4",
    "audio/webm",
]


class MediaUploadRecord(BaseModel):
    """Canonical temporary media upload record matching contracts/schemas/media.schema.json."""

    model_config = ConfigDict(extra="forbid")

    media_id: uuid.UUID
    media_type: MediaKind
    content_type: SupportedMediaMime
    size_bytes: int = Field(..., ge=1, le=MAX_MEDIA_SIZE_BYTES)
    ownership_scope: Literal["uploader_only"] = "uploader_only"
    attachment_status: MediaAttachmentStatus
    expires_at: str = Field(..., pattern=UTC_TS_PATTERN)
    signed_preview_url: str | None = None
    signed_url_expires_at: str | None = Field(default=None, pattern=UTC_TS_PATTERN)
    uploaded_by: uuid.UUID
    uploaded_at: str = Field(..., pattern=UTC_TS_PATTERN)


MediaUploadResponse = APIResponse[MediaUploadRecord]


class MediaAttachmentRef(BaseModel):
    """Attached report media reference exposing short-lived signed URLs only."""

    model_config = ConfigDict(extra="forbid")

    media_id: uuid.UUID
    media_type: MediaKind
    content_type: SupportedMediaMime
    size_bytes: int = Field(..., ge=1, le=MAX_MEDIA_SIZE_BYTES)
    signed_url: str | None = None
    signed_url_expires_at: str | None = Field(default=None, pattern=UTC_TS_PATTERN)


class ReportCreateRequest(BaseModel):
    """Canonical citizen report submission payload matching contracts/schemas/report.schema.json."""

    model_config = ConfigDict(extra="forbid")

    village_id: str = Field(..., pattern=VILLAGE_ID_PATTERN)
    segment_id: str | None = Field(default=None, pattern=SEGMENT_ID_PATTERN)
    location: GeoJSONPoint
    issue_category: RoadCondition
    description: str = Field(..., min_length=3, max_length=2000)
    landmark_text: str | None = Field(default=None, max_length=200)
    landmark_id: str | None = Field(default=None, pattern=LANDMARK_ID_PATTERN)
    observed_at: datetime
    photo_media_id: uuid.UUID | None = None
    voice_media_id: uuid.UUID | None = None

    @field_validator("description", mode="after")
    @classmethod
    def _clean_description(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 3:
            raise ValueError("Report description must contain at least 3 non-whitespace characters.")
        return cleaned

    @field_validator("observed_at", mode="after")
    @classmethod
    def _require_tz_aware(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("observed_at must be a timezone-aware ISO 8601 timestamp.")
        return value

    @model_validator(mode="after")
    def _reject_duplicate_media_ids(self) -> ReportCreateRequest:
        if (
            self.photo_media_id is not None
            and self.voice_media_id is not None
            and self.photo_media_id == self.voice_media_id
        ):
            raise ValueError("photo_media_id and voice_media_id must reference distinct media uploads.")
        return self


class ReportAISummary(BaseModel):
    """AI summary attached when inference has been executed (always requires human verification)."""

    model_config = ConfigDict(extra="forbid")

    detected_condition: RoadCondition
    severity: SeverityLevel = SeverityLevel.UNKNOWN
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    transcript: str | None = None
    provenance: Literal["ai_inferred"] = "ai_inferred"
    requires_human_verification: Literal[True] = True
    error_message: str | None = None


class ReportRecord(BaseModel):
    """Canonical citizen report detail/list item matching contracts/schemas/report.schema.json."""

    model_config = ConfigDict(extra="forbid")

    report_id: uuid.UUID
    village_id: str = Field(..., pattern=VILLAGE_ID_PATTERN)
    segment_id: str | None = Field(default=None, pattern=SEGMENT_ID_PATTERN)
    reporter_id: uuid.UUID
    location: GeoJSONPoint
    issue_category: RoadCondition
    description: str = Field(..., min_length=1)
    landmark_text: str | None = None
    landmark_id: str | None = Field(default=None, pattern=LANDMARK_ID_PATTERN)
    observed_at: str = Field(..., pattern=UTC_TS_PATTERN)
    created_at: str = Field(..., pattern=UTC_TS_PATTERN)
    updated_at: str = Field(..., pattern=UTC_TS_PATTERN)
    provenance: Literal["observed"] = "observed"
    workflow_status: ReportWorkflowStatus
    ai_analysis_status: AIAnalysisStatus
    verification_status: HumanVerificationStatus
    media: list[MediaAttachmentRef] = Field(default_factory=list)
    ai_summary: ReportAISummary | None = None


class ReportListPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[ReportRecord]
    pagination: PaginationMeta


ReportDetailResponse = APIResponse[ReportRecord]
ReportListResponse = APIResponse[ReportListPayload]
