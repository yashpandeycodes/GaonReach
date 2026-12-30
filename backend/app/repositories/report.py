"""Async PostgreSQL/PostGIS repository for private media uploads and citizen reports."""

from __future__ import annotations

import json
import logging
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    ConflictError,
    ErrorCode,
    ForbiddenError,
    NotFoundError,
    ServiceUnavailableError,
)
from app.core.logging import LOGGER_NAME
from app.models.ai_analysis import AIAnalysis
from app.models.enums import (
    AIAnalysisStatus,
    HumanVerificationStatus,
    MediaAttachmentStatus,
    MediaKind,
    ReportWorkflowStatus,
)
from app.models.landmark import Landmark
from app.models.report import Report
from app.models.report_media import ReportMedia
from app.models.road_segment import RoadSegment
from app.models.village import Village

logger = logging.getLogger(LOGGER_NAME)


@dataclass(frozen=True, slots=True)
class MediaDBRecord:
    id: uuid.UUID
    uploaded_by: uuid.UUID
    village_id: uuid.UUID
    report_id: uuid.UUID | None
    media_type: str
    mime_type: str
    storage_bucket: str
    storage_object_path: str
    size_bytes: int
    attachment_status: str
    uploaded_at: datetime
    expires_at: datetime
    attached_at: datetime | None


@dataclass(frozen=True, slots=True)
class ReportDBRecord:
    id: uuid.UUID
    reporter_id: uuid.UUID
    village_id: uuid.UUID
    village_code: str
    segment_code: str | None
    landmark_code: str | None
    location_geojson: dict[str, Any]
    issue_category: str
    description: str
    landmark_text: str | None
    observed_at: datetime
    created_at: datetime
    updated_at: datetime
    workflow_status: str
    ai_analysis_status: str
    verification_status: str
    media_items: tuple[MediaDBRecord, ...]
    latest_ai: AIAnalysis | None


def _media_from_orm(m: ReportMedia) -> MediaDBRecord:
    return MediaDBRecord(
        id=m.id,
        uploaded_by=m.uploaded_by,
        village_id=m.village_id,
        report_id=m.report_id,
        media_type=m.media_type,
        mime_type=m.mime_type,
        storage_bucket=m.storage_bucket,
        storage_object_path=m.storage_object_path,
        size_bytes=m.size_bytes,
        attachment_status=m.attachment_status,
        uploaded_at=m.uploaded_at,
        expires_at=m.expires_at,
        attached_at=m.attached_at,
    )


class ReportRepository:
    """Data-access layer for ReportMedia, atomic Report creation, and role-scoped reads."""

    async def create_media_record(
        self,
        session: AsyncSession,
        *,
        media_id: uuid.UUID,
        uploaded_by: uuid.UUID,
        village_id: uuid.UUID,
        media_type: str,
        mime_type: str,
        storage_bucket: str,
        storage_object_path: str,
        size_bytes: int,
        uploaded_at: datetime,
        expires_at: datetime,
        media_metadata: dict[str, Any] | None = None,
    ) -> MediaDBRecord:
        """Persist a new unattached ReportMedia record and commit immediately."""
        row = ReportMedia(
            id=media_id,
            uploaded_by=uploaded_by,
            village_id=village_id,
            report_id=None,
            media_type=media_type,
            mime_type=mime_type,
            storage_bucket=storage_bucket,
            storage_object_path=storage_object_path,
            size_bytes=size_bytes,
            attachment_status=MediaAttachmentStatus.UNATTACHED.value,
            uploaded_at=uploaded_at,
            expires_at=expires_at,
            attached_at=None,
            media_metadata=media_metadata,
        )
        session.add(row)
        try:
            await session.commit()
            await session.refresh(row)
        except SQLAlchemyError as exc:
            await session.rollback()
            logger.error(
                "Database error persisting uploaded media record",
                extra={"event": "media_db_persist_failed", "error_type": type(exc).__name__},
            )
            raise ServiceUnavailableError(
                "Database error while recording uploaded media metadata.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            ) from None
        return _media_from_orm(row)

    async def media_record_exists(
        self,
        session: AsyncSession,
        media_id: uuid.UUID,
    ) -> bool | None:
        """Reconcile whether a media row actually committed after an ambiguous DB error.

        Returns True if persisted, False if definitively absent, or None if the
        reconciliation lookup itself failed (ambiguous outcome).
        """
        try:
            found = (
                await session.execute(select(ReportMedia.id).where(ReportMedia.id == media_id))
            ).scalar_one_or_none()
            return found is not None
        except SQLAlchemyError:
            return None

    async def resolve_same_village_references(
        self,
        session: AsyncSession,
        *,
        village_id: uuid.UUID,
        segment_code: str | None,
        landmark_code: str | None,
    ) -> tuple[uuid.UUID | None, uuid.UUID | None]:
        """Resolve optional segment and landmark external codes within the target village."""
        segment_uuid: uuid.UUID | None = None
        landmark_uuid: uuid.UUID | None = None
        try:
            if segment_code is not None:
                segment_uuid = (
                    await session.execute(
                        select(RoadSegment.id).where(
                            RoadSegment.village_id == village_id,
                            RoadSegment.segment_code == segment_code,
                        )
                    )
                ).scalar_one_or_none()
                if segment_uuid is None:
                    raise NotFoundError(f"Road segment {segment_code!r} was not found in village.")

            if landmark_code is not None:
                landmark_uuid = (
                    await session.execute(
                        select(Landmark.id).where(
                            Landmark.village_id == village_id,
                            Landmark.landmark_code == landmark_code,
                        )
                    )
                ).scalar_one_or_none()
                if landmark_uuid is None:
                    raise NotFoundError(f"Landmark {landmark_code!r} was not found in village.")
        except NotFoundError:
            raise
        except SQLAlchemyError as exc:
            logger.error(
                "Database error resolving report references",
                extra={"event": "report_ref_lookup_failed", "error_type": type(exc).__name__},
            )
            raise ServiceUnavailableError(
                "Database error while validating village references.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            ) from None
        return segment_uuid, landmark_uuid

    async def create_report_with_media(
        self,
        session: AsyncSession,
        *,
        reporter_id: uuid.UUID,
        village_id: uuid.UUID,
        segment_id: uuid.UUID | None,
        landmark_id: uuid.UUID | None,
        lon: float,
        lat: float,
        issue_category: str,
        description: str,
        landmark_text: str | None,
        observed_at: datetime,
        now_utc: datetime,
        media_slots: list[tuple[MediaKind, uuid.UUID]],
    ) -> uuid.UUID:
        """Create report and atomically lock & attach validated user-owned media rows."""
        try:
            locked_media_by_id: dict[uuid.UUID, ReportMedia] = {}
            if media_slots:
                ordered_ids = sorted(mid for _, mid in media_slots)
                if len(set(ordered_ids)) != len(ordered_ids):
                    raise ConflictError("Duplicate media attachment IDs are not permitted.")

                lock_stmt = (
                    select(ReportMedia)
                    .where(ReportMedia.id.in_(ordered_ids))
                    .order_by(ReportMedia.id.asc())
                    .with_for_update()
                )
                locked_rows = (await session.execute(lock_stmt)).scalars().all()
                locked_media_by_id = {m.id: m for m in locked_rows}

            for expected_kind, mid in media_slots:
                media_row = locked_media_by_id.get(mid)
                if media_row is None:
                    raise NotFoundError(f"Referenced media {mid} was not found.")
                if media_row.uploaded_by != reporter_id:
                    raise ForbiddenError(
                        "You are not authorized to attach media uploaded by another user."
                    )
                if media_row.village_id != village_id:
                    raise ConflictError("Referenced media belongs to a different village.")
                if media_row.media_type != expected_kind.value:
                    raise ConflictError(
                        f"Media {mid} type {media_row.media_type!r} does not match expected slot {expected_kind.value!r}."
                    )
                if (
                    media_row.attachment_status != MediaAttachmentStatus.UNATTACHED.value
                    or media_row.report_id is not None
                ):
                    raise ConflictError(
                        "Referenced media has already been attached or is no longer unattached."
                    )
                if media_row.expires_at <= now_utc:
                    raise ConflictError("Referenced media upload has expired.")

            report_id = uuid.uuid4()
            report = Report(
                id=report_id,
                reporter_id=reporter_id,
                village_id=village_id,
                segment_id=segment_id,
                landmark_id=landmark_id,
                gps_geom=func.extensions.ST_SetSRID(func.extensions.ST_MakePoint(lon, lat), 4326),
                issue_category=issue_category,
                description=description,
                landmark_text=landmark_text,
                observed_at=observed_at,
                workflow_status=ReportWorkflowStatus.SUBMITTED.value,
                ai_analysis_status=AIAnalysisStatus.NOT_REQUESTED.value,
                verification_status=HumanVerificationStatus.COMMUNITY_REPORTED.value,
            )
            session.add(report)
            await session.flush()

            for expected_kind, mid in media_slots:
                cond_upd = (
                    update(ReportMedia)
                    .where(
                        ReportMedia.id == mid,
                        ReportMedia.uploaded_by == reporter_id,
                        ReportMedia.village_id == village_id,
                        ReportMedia.media_type == expected_kind.value,
                        ReportMedia.attachment_status == MediaAttachmentStatus.UNATTACHED.value,
                        ReportMedia.report_id.is_(None),
                        ReportMedia.expires_at > now_utc,
                    )
                    .values(
                        report_id=report_id,
                        attachment_status=MediaAttachmentStatus.ATTACHED.value,
                        attached_at=now_utc,
                    )
                    .returning(ReportMedia.id)
                )
                attached_id = (await session.execute(cond_upd)).scalar_one_or_none()
                if attached_id is None:
                    raise ConflictError("Concurrent request already claimed or expired media upload.")

            await session.commit()
            return report_id
        except (NotFoundError, ForbiddenError, ConflictError):
            await session.rollback()
            raise
        except SQLAlchemyError as exc:
            await session.rollback()
            logger.error(
                "Database error creating report atomically",
                extra={"event": "report_create_failed", "error_type": type(exc).__name__},
            )
            raise ServiceUnavailableError(
                "Database error while creating road report.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            ) from None

    async def _attach_children(
        self,
        session: AsyncSession,
        report_rows: list[Any],
    ) -> list[ReportDBRecord]:
        if not report_rows:
            return []

        report_ids = [r.id for r in report_rows]
        media_stmt = (
            select(ReportMedia)
            .where(ReportMedia.report_id.in_(report_ids))
            .order_by(ReportMedia.uploaded_at.asc(), ReportMedia.id.asc())
        )
        ai_stmt = (
            select(AIAnalysis)
            .where(AIAnalysis.report_id.in_(report_ids))
            .order_by(AIAnalysis.created_at.desc())
        )
        media_rows = (await session.execute(media_stmt)).scalars().all()
        ai_rows = (await session.execute(ai_stmt)).scalars().all()

        media_by_report: dict[uuid.UUID, list[MediaDBRecord]] = {rid: [] for rid in report_ids}
        for m in media_rows:
            if m.report_id is not None and m.report_id in media_by_report:
                media_by_report[m.report_id].append(_media_from_orm(m))

        ai_by_report: dict[uuid.UUID, AIAnalysis] = {}
        for ai in ai_rows:
            ai_by_report.setdefault(ai.report_id, ai)

        return [
            ReportDBRecord(
                id=r.id,
                reporter_id=r.reporter_id,
                village_id=r.village_id,
                village_code=r.village_code,
                segment_code=r.segment_code,
                landmark_code=r.landmark_code,
                location_geojson=json.loads(r.location_geojson),
                issue_category=r.issue_category,
                description=r.description,
                landmark_text=r.landmark_text,
                observed_at=r.observed_at,
                created_at=r.created_at,
                updated_at=r.updated_at,
                workflow_status=r.workflow_status,
                ai_analysis_status=r.ai_analysis_status,
                verification_status=r.verification_status,
                media_items=tuple(media_by_report.get(r.id, [])),
                latest_ai=ai_by_report.get(r.id),
            )
            for r in report_rows
        ]

    def _base_report_select(self):
        return (
            select(
                Report.id,
                Report.reporter_id,
                Report.village_id,
                Village.village_code.label("village_code"),
                RoadSegment.segment_code.label("segment_code"),
                Landmark.landmark_code.label("landmark_code"),
                func.extensions.ST_AsGeoJSON(Report.gps_geom).label("location_geojson"),
                Report.issue_category,
                Report.description,
                Report.landmark_text,
                Report.observed_at,
                Report.created_at,
                Report.updated_at,
                Report.workflow_status,
                Report.ai_analysis_status,
                Report.verification_status,
            )
            .join(Village, Report.village_id == Village.id)
            .outerjoin(
                RoadSegment,
                (Report.village_id == RoadSegment.village_id)
                & (Report.segment_id == RoadSegment.id),
            )
            .outerjoin(
                Landmark,
                (Report.village_id == Landmark.village_id)
                & (Report.landmark_id == Landmark.id),
            )
        )

    async def get_report_by_id(
        self,
        session: AsyncSession,
        report_id: uuid.UUID,
    ) -> ReportDBRecord | None:
        stmt = self._base_report_select().where(Report.id == report_id)
        try:
            row = (await session.execute(stmt)).first()
            if row is None:
                return None
            records = await self._attach_children(session, [row])
            return records[0]
        except SQLAlchemyError as exc:
            logger.error(
                "Database error retrieving report",
                extra={"event": "report_get_failed", "error_type": type(exc).__name__},
            )
            raise ServiceUnavailableError(
                "Database error while retrieving report.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            ) from None

    async def list_reports(
        self,
        session: AsyncSession,
        *,
        page: int,
        page_size: int,
        reporter_id_filter: uuid.UUID | None = None,
        village_code: str | None = None,
        verification_status: str | None = None,
    ) -> tuple[list[ReportDBRecord], int]:
        filters = []
        if reporter_id_filter is not None:
            filters.append(Report.reporter_id == reporter_id_filter)
        if village_code is not None:
            filters.append(Village.village_code == village_code)
        if verification_status is not None:
            filters.append(Report.verification_status == verification_status)

        count_stmt = select(func.count(Report.id)).join(Village, Report.village_id == Village.id)
        list_stmt = self._base_report_select()
        for cond in filters:
            count_stmt = count_stmt.where(cond)
            list_stmt = list_stmt.where(cond)

        list_stmt = (
            list_stmt.order_by(Report.created_at.desc(), Report.id.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        try:
            total_items = int((await session.execute(count_stmt)).scalar_one())
            rows = (await session.execute(list_stmt)).all()
            records = await self._attach_children(session, list(rows))
            return records, total_items
        except SQLAlchemyError as exc:
            logger.error(
                "Database error listing reports",
                extra={"event": "report_list_failed", "error_type": type(exc).__name__},
            )
            raise ServiceUnavailableError(
                "Database error while listing reports.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            ) from None
