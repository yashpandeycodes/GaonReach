"""Pydantic v2 schemas aligned with contracts/schemas/verification.schema.json."""

from __future__ import annotations

import re
import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import (
    HumanVerificationStatus,
    ReportWorkflowStatus,
    RoadCondition,
    VerificationDecision,
)
from app.schemas.common import APIResponse
from app.schemas.villages import OBSERVATION_ID_PATTERN, UTC_TS_PATTERN

_OBS_RE = re.compile(OBSERVATION_ID_PATTERN)


class ReportVerificationRequest(BaseModel):
    """Canonical administrator verification payload (reviewer & timestamp are server-assigned)."""

    model_config = ConfigDict(extra="forbid")

    decision: VerificationDecision
    confirmed_condition: RoadCondition | None = None
    is_closed_confirmed: bool
    reviewer_notes: str | None = Field(default=None, max_length=2000)
    evidence_observation_ids: list[str] = Field(default_factory=list)

    @field_validator("reviewer_notes", mode="after")
    @classmethod
    def _clean_notes(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned if cleaned else None

    @field_validator("evidence_observation_ids", mode="after")
    @classmethod
    def _validate_obs_ids(cls, value: list[str]) -> list[str]:
        deduped: list[str] = []
        seen: set[str] = set()
        for item in value:
            if not _OBS_RE.fullmatch(item):
                raise ValueError(f"Invalid observation identifier {item!r}.")
            if item not in seen:
                seen.add(item)
                deduped.append(item)
        return deduped


class ReportVerificationRecord(BaseModel):
    """Immutable verification audit response matching verification.schema.json."""

    model_config = ConfigDict(extra="forbid")

    verification_id: uuid.UUID
    report_id: uuid.UUID
    reviewer_id: uuid.UUID
    decision: VerificationDecision
    previous_verification_status: HumanVerificationStatus
    new_verification_status: HumanVerificationStatus
    new_workflow_status: ReportWorkflowStatus
    is_closed_confirmed: bool
    reviewer_notes: str | None = None
    evidence_observation_ids: list[str] = Field(default_factory=list)
    provenance: Literal["verified"] = "verified"
    verified_at: str = Field(..., pattern=UTC_TS_PATTERN)


ReportVerificationResponse = APIResponse[ReportVerificationRecord]
