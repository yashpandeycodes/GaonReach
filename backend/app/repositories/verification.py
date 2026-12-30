"""Atomic PostgreSQL repository for append-only administrator report verification."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, ErrorCode, NotFoundError, ServiceUnavailableError
from app.models.enums import (
    DataProvenance,
    HumanVerificationStatus,
    ObservationSourceType,
    ReportWorkflowStatus,
    SeverityLevel,
    VerificationDecision,
)
from app.models.report import Report
from app.models.road_observation import RoadObservation
from app.models.road_segment import RoadSegment
from app.models.verification import Verification

_ALLOWED_OPEN_WORKFLOWS: frozenset[str] = frozenset(
    {
        ReportWorkflowStatus.SUBMITTED.value,
        ReportWorkflowStatus.AI_ANALYZING.value,
        ReportWorkflowStatus.PENDING_VERIFICATION.value,
        ReportWorkflowStatus.DISPUTED.value,
    }
)


@dataclass(frozen=True, slots=True)
class VerificationTransitionResult:
    """Computed target report and verification states from the transition matrix."""

    new_verification_status: HumanVerificationStatus
    new_workflow_status: ReportWorkflowStatus


def resolve_verification_transition(
    *,
    current_workflow: str,
    current_verification: str,
    decision: VerificationDecision,
) -> VerificationTransitionResult:
    """Enforce explicit verification state machine without inventing unsupported enums."""
    if current_workflow not in _ALLOWED_OPEN_WORKFLOWS:
        raise ConflictError(
            f"Report is in terminal workflow state {current_workflow!r} and cannot be re-verified.",
            code=ErrorCode.INVALID_STATE,
        )

    if decision == VerificationDecision.CONFIRMED:
        if current_verification == HumanVerificationStatus.CONFIRMED.value:
            raise ConflictError(
                "Report has already been confirmed.",
                code=ErrorCode.INVALID_STATE,
            )
        return VerificationTransitionResult(
            new_verification_status=HumanVerificationStatus.CONFIRMED,
            new_workflow_status=ReportWorkflowStatus.VERIFIED,
        )

    if decision == VerificationDecision.REJECTED:
        return VerificationTransitionResult(
            new_verification_status=HumanVerificationStatus.REJECTED,
            new_workflow_status=ReportWorkflowStatus.REJECTED,
        )

    if decision == VerificationDecision.NEEDS_REVIEW:
        if (
            current_workflow == ReportWorkflowStatus.PENDING_VERIFICATION.value
            and current_verification == HumanVerificationStatus.PENDING_REVIEW.value
        ):
            raise ConflictError(
                "Report is already awaiting clarification under pending_review.",
                code=ErrorCode.INVALID_STATE,
            )
        return VerificationTransitionResult(
            new_verification_status=HumanVerificationStatus.PENDING_REVIEW,
            new_workflow_status=ReportWorkflowStatus.PENDING_VERIFICATION,
        )

    if decision == VerificationDecision.DISPUTED:
        if (
            current_workflow == ReportWorkflowStatus.DISPUTED.value
            and current_verification == HumanVerificationStatus.DISPUTED.value
        ):
            raise ConflictError(
                "Report is already marked disputed.",
                code=ErrorCode.INVALID_STATE,
            )
        return VerificationTransitionResult(
            new_verification_status=HumanVerificationStatus.DISPUTED,
            new_workflow_status=ReportWorkflowStatus.DISPUTED,
        )

    raise ConflictError("Unsupported verification decision.", code=ErrorCode.INVALID_STATE)


@dataclass(frozen=True, slots=True)
class PersistedVerification:
    """Committed database verification audit snapshot."""

    verification_id: uuid.UUID
    report_id: uuid.UUID
    reviewer_id: uuid.UUID
    decision: VerificationDecision
    previous_verification_status: HumanVerificationStatus
    new_verification_status: HumanVerificationStatus
    new_workflow_status: ReportWorkflowStatus
    is_closed_confirmed: bool
    reviewer_notes: str | None
    evidence_observation_ids: list[str]
    verified_at: datetime


class VerificationRepository:
    """Atomic verification persistence with pessimistic row locking and audit appending."""

    async def apply_verification(
        self,
        session: AsyncSession,
        *,
        report_id: uuid.UUID,
        reviewer_id: uuid.UUID,
        decision: VerificationDecision,
        confirmed_condition: str | None,
        is_closed_confirmed: bool,
        reviewer_notes: str | None,
        evidence_observation_ids: list[str],
        verified_at: datetime,
    ) -> PersistedVerification:
        """Lock report, validate transition & evidence, append audit, and optionally create observation."""
        try:
            report_row = (
                await session.execute(
                    select(Report).where(Report.id == report_id).with_for_update()
                )
            ).scalar_one_or_none()
            if report_row is None:
                raise NotFoundError(f"Report {report_id} was not found.")

            transition = resolve_verification_transition(
                current_workflow=report_row.workflow_status,
                current_verification=report_row.verification_status,
                decision=decision,
            )

            if evidence_observation_ids:
                existing_obs = set(
                    (
                        await session.execute(
                            select(RoadObservation.observation_code).where(
                                RoadObservation.village_id == report_row.village_id,
                                RoadObservation.observation_code.in_(evidence_observation_ids),
                            )
                        )
                    )
                    .scalars()
                    .all()
                )
                missing_obs = [c for c in evidence_observation_ids if c not in existing_obs]
                if missing_obs:
                    raise NotFoundError(
                        f"Referenced observation(s) {missing_obs} were not found in report village."
                    )

            prev_status = HumanVerificationStatus(report_row.verification_status)
            verif_id = uuid.uuid4()
            audit_row = Verification(
                id=verif_id,
                report_id=report_row.id,
                reviewer_id=reviewer_id,
                decision=decision.value,
                previous_verification_status=prev_status.value,
                new_verification_status=transition.new_verification_status.value,
                is_closed_confirmed=is_closed_confirmed,
                reviewer_notes=reviewer_notes,
                evidence_observation_ids=list(evidence_observation_ids),
                verified_at=verified_at,
            )
            session.add(audit_row)

            report_row.verification_status = transition.new_verification_status.value
            report_row.workflow_status = transition.new_workflow_status.value

            if decision == VerificationDecision.CONFIRMED and report_row.segment_id is not None:
                # Guard against duplicate confirmed observation creation for the same report
                prior_verified_obs = (
                    await session.execute(
                        select(RoadObservation.id).where(
                            RoadObservation.report_id == report_row.id,
                            RoadObservation.provenance == DataProvenance.VERIFIED.value,
                        )
                    )
                ).scalar_one_or_none()

                if prior_verified_obs is None:
                    effective_cond = confirmed_condition or report_row.issue_category
                    obs_row = RoadObservation(
                        observation_code=None,
                        village_id=report_row.village_id,
                        segment_id=report_row.segment_id,
                        report_id=report_row.id,
                        source_type=ObservationSourceType.FIELD_INSPECTION.value,
                        condition=effective_cond,
                        severity=SeverityLevel.UNKNOWN.value,
                        confidence=None,
                        verification_status=HumanVerificationStatus.CONFIRMED.value,
                        provenance=DataProvenance.VERIFIED.value,
                        is_synthetic=False,
                        description=reviewer_notes or report_row.description,
                        observed_at=report_row.observed_at,
                        evidence_metadata={
                            "verification_id": str(verif_id),
                            "referenced_observation_ids": list(evidence_observation_ids),
                            "is_closed_confirmed": is_closed_confirmed,
                        },
                    )
                    session.add(obs_row)

                if is_closed_confirmed:
                    seg_row = (
                        await session.execute(
                            select(RoadSegment)
                            .where(
                                RoadSegment.village_id == report_row.village_id,
                                RoadSegment.id == report_row.segment_id,
                            )
                            .with_for_update()
                        )
                    ).scalar_one_or_none()
                    if seg_row is not None:
                        seg_row.is_closed_confirmed = True

            await session.commit()
        except (NotFoundError, ConflictError):
            await session.rollback()
            raise
        except SQLAlchemyError as exc:
            await session.rollback()
            raise ServiceUnavailableError(
                "Database error applying verification decision.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            ) from exc

        return PersistedVerification(
            verification_id=verif_id,
            report_id=report_id,
            reviewer_id=reviewer_id,
            decision=decision,
            previous_verification_status=prev_status,
            new_verification_status=transition.new_verification_status,
            new_workflow_status=transition.new_workflow_status,
            is_closed_confirmed=is_closed_confirmed,
            reviewer_notes=reviewer_notes,
            evidence_observation_ids=list(evidence_observation_ids),
            verified_at=verified_at,
        )
