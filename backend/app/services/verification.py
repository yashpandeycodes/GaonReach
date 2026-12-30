"""Administrator verification orchestration and semantic boundary enforcement."""

from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestError, ConflictError, ErrorCode
from app.models.enums import VerificationDecision
from app.repositories.verification import VerificationRepository
from app.schemas.common import format_utc_timestamp, utc_now
from app.schemas.verification import ReportVerificationRecord, ReportVerificationRequest
from app.services.auth import AuthenticatedUser


class VerificationService:
    """Validates administrator verification semantics and appends immutable audit records."""

    def __init__(self, *, repo: VerificationRepository | None = None) -> None:
        self._repo = repo or VerificationRepository()

    async def verify_report(
        self,
        session: AsyncSession,
        *,
        report_id: uuid.UUID,
        administrator: AuthenticatedUser,
        payload: ReportVerificationRequest,
    ) -> ReportVerificationRecord:
        if payload.is_closed_confirmed and payload.decision != VerificationDecision.CONFIRMED:
            raise ConflictError(
                "Road closure confirmation (is_closed_confirmed=true) is only permitted when decision='confirmed'.",
                code=ErrorCode.INVALID_STATE,
            )

        if payload.decision == VerificationDecision.NEEDS_REVIEW and not payload.reviewer_notes:
            raise BadRequestError(
                "reviewer_notes explaining required citizen clarification must be supplied when decision='needs_review'."
            )

        persisted = await self._repo.apply_verification(
            session,
            report_id=report_id,
            reviewer_id=administrator.user_id,
            decision=payload.decision,
            confirmed_condition=(
                payload.confirmed_condition.value
                if payload.confirmed_condition is not None
                else None
            ),
            is_closed_confirmed=payload.is_closed_confirmed,
            reviewer_notes=payload.reviewer_notes,
            evidence_observation_ids=payload.evidence_observation_ids,
            verified_at=utc_now(),
        )

        return ReportVerificationRecord(
            verification_id=persisted.verification_id,
            report_id=persisted.report_id,
            reviewer_id=persisted.reviewer_id,
            decision=persisted.decision,
            previous_verification_status=persisted.previous_verification_status,
            new_verification_status=persisted.new_verification_status,
            new_workflow_status=persisted.new_workflow_status,
            is_closed_confirmed=persisted.is_closed_confirmed,
            reviewer_notes=persisted.reviewer_notes,
            evidence_observation_ids=persisted.evidence_observation_ids,
            provenance="verified",
            verified_at=format_utc_timestamp(persisted.verified_at),
        )
