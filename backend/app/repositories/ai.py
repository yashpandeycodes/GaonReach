"""Async PostgreSQL repository for AI inference lookup, lifecycle guards, and persistence."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    ConflictError,
    ErrorCode,
    ForbiddenError,
    NotFoundError,
    ServiceUnavailableError,
)
from app.models.ai_analysis import AIAnalysis
from app.models.enums import (
    AIAnalysisStatus,
    AIAnalysisType,
    DataProvenance,
    MediaKind,
    ReportWorkflowStatus,
    UserRole,
)
from app.models.landmark import Landmark
from app.models.report import Report
from app.models.report_media import ReportMedia
from app.models.road_observation import RoadObservation
from app.models.road_segment import RoadSegment
from app.models.village import Village
from app.services.auth import AuthenticatedUser

_PRIVILEGED_ROLES = frozenset({UserRole.EMERGENCY_RESPONDER, UserRole.ADMINISTRATOR})


@dataclass(frozen=True, slots=True)
class AuthorizedMediaContext:
    """Authorized media and owning report metadata safe for internal AI retrieval."""

    village_id: uuid.UUID
    village_code: str
    report_id: uuid.UUID
    media_id: uuid.UUID
    media_type: str
    mime_type: str
    storage_object_path: str
    size_bytes: int
    segment_code: str | None
    observed_at: datetime
    lon: float
    lat: float


@dataclass(frozen=True, slots=True)
class PassabilityDBContext:
    """Authoritative village segment, observation, report, and AI evidence bundle."""

    village_id: uuid.UUID
    village_code: str
    segment_id: uuid.UUID
    segment_code: str
    surface: str | None
    width_m: float | None
    baseline_condition: str
    is_closed_confirmed: bool
    observations: list[dict[str, Any]]
    reports: list[dict[str, Any]]
    landmark_catalog: list[dict[str, Any]]


class AIRepository:
    """Database persistence and access checks for Phase 6 AI operations."""

    async def resolve_authorized_media(
        self,
        session: AsyncSession,
        *,
        user: AuthenticatedUser,
        village_code: str,
        report_id: uuid.UUID | None,
        media_id: uuid.UUID | None,
        expected_media_type: MediaKind,
        expected_segment_code: str | None = None,
    ) -> AuthorizedMediaContext:
        """Resolve authorized report+media metadata without exposing storage paths to callers."""
        try:
            village_id = (
                await session.execute(select(Village.id).where(Village.village_code == village_code))
            ).scalar_one_or_none()
            if village_id is None:
                raise NotFoundError(f"Village {village_code!r} was not found.")

            report_row: Report | None = None
            media_row: ReportMedia | None = None

            if media_id is not None:
                media_row = (
                    await session.execute(select(ReportMedia).where(ReportMedia.id == media_id))
                ).scalar_one_or_none()
                if media_row is None:
                    raise NotFoundError(f"Media upload {media_id} was not found.")
                if media_row.village_id != village_id:
                    raise ConflictError("Referenced media belongs to a different village.")
                if media_row.media_type != expected_media_type.value:
                    raise ConflictError(
                        f"Referenced media type {media_row.media_type!r} does not match expected {expected_media_type.value!r}."
                    )
                if media_row.report_id is None:
                    # Schema enforces ai_analyses.report_id NOT NULL; reject unattached uploads cleanly
                    raise ConflictError(
                        "Media upload must be attached to a submitted report before AI analysis."
                    )
                if report_id is not None and media_row.report_id != report_id:
                    raise ConflictError("Referenced media is not attached to the specified report.")
                report_id = media_row.report_id

            assert report_id is not None
            report_row = (
                await session.execute(
                    select(Report).where(Report.id == report_id)
                )
            ).scalar_one_or_none()
            if report_row is None:
                raise NotFoundError(f"Report {report_id} was not found.")
            if report_row.village_id != village_id:
                raise ConflictError("Referenced report belongs to a different village.")

            if (
                report_row.reporter_id != user.user_id
                and user.role not in _PRIVILEGED_ROLES
            ):
                raise ForbiddenError(
                    "You are not authorized to analyze media for another user's report."
                )

            if media_row is None:
                media_row = (
                    await session.execute(
                        select(ReportMedia)
                        .where(
                            ReportMedia.report_id == report_row.id,
                            ReportMedia.media_type == expected_media_type.value,
                        )
                        .order_by(ReportMedia.uploaded_at.desc())
                    )
                ).scalars().first()
                if media_row is None:
                    raise NotFoundError(
                        f"Report {report_row.id} has no attached {expected_media_type.value} media."
                    )

            seg_code: str | None = None
            if report_row.segment_id is not None:
                seg_code = (
                    await session.execute(
                        select(RoadSegment.segment_code).where(RoadSegment.id == report_row.segment_id)
                    )
                ).scalar_one_or_none()
            if expected_segment_code is not None:
                seg_exists = (
                    await session.execute(
                        select(RoadSegment.id).where(
                            RoadSegment.village_id == village_id,
                            RoadSegment.segment_code == expected_segment_code,
                        )
                    )
                ).scalar_one_or_none()
                if seg_exists is None:
                    raise NotFoundError(f"Road segment {expected_segment_code!r} was not found.")

            coords_row = (
                await session.execute(
                    select(
                        func.extensions.ST_X(Report.gps_geom).label("lon"),
                        func.extensions.ST_Y(Report.gps_geom).label("lat"),
                    ).where(Report.id == report_row.id)
                )
            ).first()
            lon = float(coords_row.lon) if coords_row is not None else 0.0
            lat = float(coords_row.lat) if coords_row is not None else 0.0
        except (NotFoundError, ForbiddenError, ConflictError):
            raise
        except SQLAlchemyError as exc:
            raise ServiceUnavailableError(
                "Database error resolving AI media context.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            ) from exc

        return AuthorizedMediaContext(
            village_id=village_id,
            village_code=village_code,
            report_id=report_row.id,
            media_id=media_row.id,
            media_type=media_row.media_type,
            mime_type=media_row.mime_type,
            storage_object_path=media_row.storage_object_path,
            size_bytes=media_row.size_bytes,
            segment_code=seg_code,
            observed_at=report_row.observed_at,
            lon=lon,
            lat=lat,
        )

    async def list_village_landmarks(
        self,
        session: AsyncSession,
        *,
        village_id: uuid.UUID,
    ) -> list[dict[str, Any]]:
        try:
            rows = (
                await session.execute(
                    select(
                        Landmark.landmark_code,
                        Landmark.name,
                        Landmark.local_aliases,
                        Landmark.hindi_aliases,
                    )
                    .where(Landmark.village_id == village_id)
                    .order_by(Landmark.landmark_code.asc())
                )
            ).mappings().all()
            return [dict(r) for r in rows]
        except SQLAlchemyError as exc:
            raise ServiceUnavailableError(
                "Database error loading village landmarks.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            ) from exc

    async def begin_analysis(
        self,
        session: AsyncSession,
        *,
        report_id: uuid.UUID,
        media_id: uuid.UUID | None,
        analysis_type: AIAnalysisType,
    ) -> uuid.UUID:
        """Lock report row, reject duplicate concurrent pending runs, and record pending analysis."""
        try:
            report_row = (
                await session.execute(
                    select(Report).where(Report.id == report_id).with_for_update()
                )
            ).scalar_one_or_none()
            if report_row is None:
                raise NotFoundError(f"Report {report_id} was not found.")

            pending_stmt = select(AIAnalysis.id).where(
                AIAnalysis.report_id == report_id,
                AIAnalysis.analysis_type == analysis_type.value,
                AIAnalysis.status == AIAnalysisStatus.PENDING.value,
            )
            if media_id is not None:
                pending_stmt = pending_stmt.where(AIAnalysis.media_id == media_id)
            if (await session.execute(pending_stmt)).scalar_one_or_none() is not None:
                raise ConflictError(
                    "An AI analysis of this type is already pending for the target media."
                )

            analysis_id = uuid.uuid4()
            analysis = AIAnalysis(
                id=analysis_id,
                report_id=report_id,
                media_id=media_id,
                analysis_type=analysis_type.value,
                status=AIAnalysisStatus.PENDING.value,
                structured_payload=None,
                confidence=None,
                provenance=DataProvenance.AI_INFERRED.value,
                requires_human_verification=True,
            )
            session.add(analysis)
            report_row.ai_analysis_status = AIAnalysisStatus.PENDING.value
            if report_row.workflow_status == ReportWorkflowStatus.SUBMITTED.value:
                report_row.workflow_status = ReportWorkflowStatus.AI_ANALYZING.value
            await session.commit()
            return analysis_id
        except (NotFoundError, ConflictError):
            await session.rollback()
            raise
        except SQLAlchemyError as exc:
            await session.rollback()
            raise ServiceUnavailableError(
                "Database error initializing AI analysis state.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            ) from exc

    async def finalize_analysis(
        self,
        session: AsyncSession,
        *,
        analysis_id: uuid.UUID,
        report_id: uuid.UUID,
        status: AIAnalysisStatus,
        structured_payload: dict[str, Any] | None,
        confidence: float | None,
        model_provider: str | None,
        model_version: str | None,
        processing_duration_ms: int | None,
        failure_category: str | None,
        completed_at: datetime,
    ) -> None:
        """Persist analysis outcome and recompute aggregate report status safely."""
        try:
            report_row = (
                await session.execute(
                    select(Report).where(Report.id == report_id).with_for_update()
                )
            ).scalar_one_or_none()
            analysis_row = (
                await session.execute(select(AIAnalysis).where(AIAnalysis.id == analysis_id))
            ).scalar_one_or_none()
            if report_row is None or analysis_row is None:
                await session.rollback()
                return

            analysis_row.status = status.value
            analysis_row.structured_payload = structured_payload
            analysis_row.confidence = confidence
            analysis_row.model_provider = model_provider
            analysis_row.model_version = model_version
            analysis_row.processing_duration_ms = processing_duration_ms
            analysis_row.failure_category = failure_category
            analysis_row.completed_at = completed_at

            await session.flush()

            all_statuses = set(
                (
                    await session.execute(
                        select(AIAnalysis.status).where(AIAnalysis.report_id == report_id)
                    )
                ).scalars().all()
            )
            if AIAnalysisStatus.PENDING.value in all_statuses:
                agg = AIAnalysisStatus.PENDING.value
            elif AIAnalysisStatus.COMPLETED.value in all_statuses:
                agg = AIAnalysisStatus.COMPLETED.value
            elif AIAnalysisStatus.UNAVAILABLE.value in all_statuses:
                agg = AIAnalysisStatus.UNAVAILABLE.value
            else:
                agg = AIAnalysisStatus.FAILED.value

            report_row.ai_analysis_status = agg
            if (
                report_row.workflow_status == ReportWorkflowStatus.AI_ANALYZING.value
                and agg != AIAnalysisStatus.PENDING.value
            ):
                report_row.workflow_status = ReportWorkflowStatus.PENDING_VERIFICATION.value
            await session.commit()
        except SQLAlchemyError as exc:
            await session.rollback()
            raise ServiceUnavailableError(
                "Database error saving AI analysis result.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            ) from exc

    async def load_passability_context(
        self,
        session: AsyncSession,
        *,
        village_code: str,
        segment_code: str,
        observation_codes: list[str],
        report_ids: list[uuid.UUID],
    ) -> PassabilityDBContext:
        """Load authoritative road segment, observation, and report evidence for passability."""
        try:
            village_id = (
                await session.execute(select(Village.id).where(Village.village_code == village_code))
            ).scalar_one_or_none()
            if village_id is None:
                raise NotFoundError(f"Village {village_code!r} was not found.")

            seg_row = (
                await session.execute(
                    select(RoadSegment).where(
                        RoadSegment.village_id == village_id,
                        RoadSegment.segment_code == segment_code,
                    )
                )
            ).scalar_one_or_none()
            if seg_row is None:
                raise NotFoundError(
                    f"Road segment {segment_code!r} was not found in village {village_code!r}."
                )

            obs_stmt = (
                select(RoadObservation)
                .where(
                    RoadObservation.village_id == village_id,
                    RoadObservation.segment_id == seg_row.id,
                )
                .order_by(RoadObservation.observed_at.desc())
            )
            if observation_codes:
                obs_stmt = obs_stmt.where(RoadObservation.observation_code.in_(observation_codes))
            obs_rows = (await session.execute(obs_stmt)).scalars().all()
            if observation_codes:
                found_codes = {o.observation_code for o in obs_rows if o.observation_code}
                missing = [c for c in observation_codes if c not in found_codes]
                if missing:
                    raise NotFoundError(
                        f"Referenced observation(s) {missing} were not found on segment {segment_code!r}."
                    )

            rep_rows: list[Report] = []
            if report_ids:
                rep_rows = list(
                    (
                        await session.execute(
                            select(Report).where(
                                Report.village_id == village_id,
                                Report.id.in_(report_ids),
                            )
                        )
                    ).scalars().all()
                )
                found_rids = {r.id for r in rep_rows}
                missing_rids = [str(rid) for rid in report_ids if rid not in found_rids]
                if missing_rids:
                    raise NotFoundError(
                        f"Referenced report(s) {missing_rids} were not found in village {village_code!r}."
                    )

            landmarks = await self.list_village_landmarks(session, village_id=village_id)
        except NotFoundError:
            raise
        except SQLAlchemyError as exc:
            raise ServiceUnavailableError(
                "Database error loading passability evidence.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            ) from exc

        return PassabilityDBContext(
            village_id=village_id,
            village_code=village_code,
            segment_id=seg_row.id,
            segment_code=seg_row.segment_code,
            surface=seg_row.surface,
            width_m=seg_row.width_m,
            baseline_condition=seg_row.baseline_condition,
            is_closed_confirmed=seg_row.is_closed_confirmed,
            observations=[
                {
                    "observation_code": o.observation_code,
                    "condition": o.condition,
                    "severity": o.severity,
                    "confidence": o.confidence,
                    "verification_status": o.verification_status,
                    "provenance": o.provenance,
                    "observed_at": o.observed_at,
                }
                for o in obs_rows
            ],
            reports=[
                {
                    "id": r.id,
                    "condition": r.issue_category,
                    "verification_status": r.verification_status,
                    "provenance": DataProvenance.OBSERVED.value,
                    "observed_at": r.observed_at,
                }
                for r in rep_rows
            ],
            landmark_catalog=landmarks,
        )

    async def record_passability_analysis(
        self,
        session: AsyncSession,
        *,
        report_id: uuid.UUID,
        assessment: dict[str, Any],
        confidence: float | None,
        duration_ms: int,
        completed_at: datetime,
    ) -> None:
        """Persist passability AIAnalysis only when linked to a legitimate caller-referenced Report."""
        try:
            row = AIAnalysis(
                report_id=report_id,
                media_id=None,
                analysis_type=AIAnalysisType.PASSABILITY.value,
                status=AIAnalysisStatus.COMPLETED.value,
                structured_payload=assessment,
                confidence=confidence,
                provenance=DataProvenance.AI_INFERRED.value,
                requires_human_verification=True,
                model_provider="gaonreach_intelligence",
                model_version="rule_based_passability_v1",
                processing_duration_ms=duration_ms,
                completed_at=completed_at,
            )
            session.add(row)
            await session.commit()
        except SQLAlchemyError:
            await session.rollback()
