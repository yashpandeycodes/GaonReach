"""Citizen report submission, authorization, listing, and signed media orchestration."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.exceptions import ForbiddenError, NotFoundError
from app.integrations.supabase_storage import SupabaseStorageClient
from app.models.enums import (
    AIAnalysisStatus,
    HumanVerificationStatus,
    MediaKind,
    ReportWorkflowStatus,
    RoadCondition,
    SeverityLevel,
    UserRole,
)
from app.repositories.report import ReportDBRecord, ReportRepository
from app.schemas.common import build_pagination_meta, format_utc_timestamp, utc_now
from app.schemas.reports import (
    MediaAttachmentRef,
    ReportAISummary,
    ReportCreateRequest,
    ReportListPayload,
    ReportRecord,
)
from app.schemas.villages import GeoJSONPoint
from app.services.auth import AuthenticatedUser
from app.services.village import VillageService

_PRIVILEGED_REPORT_ROLES = frozenset({UserRole.EMERGENCY_RESPONDER, UserRole.ADMINISTRATOR})


class ReportService:
    """Business logic for citizen report submissions and access-controlled reads."""

    def __init__(
        self,
        *,
        settings: Settings,
        storage_client: SupabaseStorageClient | None = None,
        village_service: VillageService | None = None,
        report_repo: ReportRepository | None = None,
    ) -> None:
        self._settings = settings
        self._storage = storage_client
        self._village_service = village_service or VillageService()
        self._repo = report_repo or ReportRepository()

    async def _build_report_record(
        self,
        record: ReportDBRecord,
        *,
        include_signed_urls: bool = True,
    ) -> ReportRecord:
        media_refs: list[MediaAttachmentRef] = []
        for m in record.media_items:
            signed_url: str | None = None
            signed_expires: str | None = None
            if (
                include_signed_urls
                and self._storage is not None
                and self._storage.is_configured
            ):
                signed = await self._storage.create_signed_url(
                    object_path=m.storage_object_path,
                    expires_in_seconds=int(self._settings.media_signed_url_ttl_seconds),
                )
                if signed is not None:
                    signed_url, exp_dt = signed
                    signed_expires = format_utc_timestamp(exp_dt)
            media_refs.append(
                MediaAttachmentRef(
                    media_id=m.id,
                    media_type=MediaKind(m.media_type),
                    content_type=m.mime_type,  # type: ignore[arg-type]
                    size_bytes=m.size_bytes,
                    signed_url=signed_url,
                    signed_url_expires_at=signed_expires,
                )
            )

        ai_summary: ReportAISummary | None = None
        if record.latest_ai is not None:
            ai = record.latest_ai
            payload = ai.structured_payload or {}
            detected_cond = str(payload.get("detected_condition") or RoadCondition.UNKNOWN.value)
            sev_val = str(payload.get("severity") or SeverityLevel.UNKNOWN.value)
            ai_summary = ReportAISummary(
                detected_condition=RoadCondition(detected_cond),
                severity=SeverityLevel(sev_val),
                confidence=float(ai.confidence) if ai.confidence is not None else None,
                transcript=payload.get("transcript") if isinstance(payload.get("transcript"), str) else None,
                provenance="ai_inferred",
                requires_human_verification=True,
                error_message=ai.failure_category,
            )

        return ReportRecord(
            report_id=record.id,
            village_id=record.village_code,
            segment_id=record.segment_code,
            reporter_id=record.reporter_id,
            location=GeoJSONPoint(coordinates=record.location_geojson["coordinates"]),
            issue_category=RoadCondition(record.issue_category),
            description=record.description,
            landmark_text=record.landmark_text,
            landmark_id=record.landmark_code,
            observed_at=format_utc_timestamp(record.observed_at),
            created_at=format_utc_timestamp(record.created_at),
            updated_at=format_utc_timestamp(record.updated_at),
            provenance="observed",
            workflow_status=ReportWorkflowStatus(record.workflow_status),
            ai_analysis_status=AIAnalysisStatus(record.ai_analysis_status),
            verification_status=HumanVerificationStatus(record.verification_status),
            media=media_refs,
            ai_summary=ai_summary,
        )

    async def create_report(
        self,
        session: AsyncSession,
        *,
        user: AuthenticatedUser,
        payload: ReportCreateRequest,
    ) -> ReportRecord:
        village = await self._village_service.get_village_identity_or_404(
            session, payload.village_id
        )
        segment_uuid, landmark_uuid = await self._repo.resolve_same_village_references(
            session,
            village_id=village.id,
            segment_code=payload.segment_id,
            landmark_code=payload.landmark_id,
        )

        media_slots: list[tuple[MediaKind, uuid.UUID]] = []
        if payload.photo_media_id is not None:
            media_slots.append((MediaKind.IMAGE, payload.photo_media_id))
        if payload.voice_media_id is not None:
            media_slots.append((MediaKind.VOICE, payload.voice_media_id))

        lon, lat = payload.location.coordinates[0], payload.location.coordinates[1]
        observed_utc = payload.observed_at.astimezone(timezone.utc)
        now_utc: datetime = utc_now()

        report_id = await self._repo.create_report_with_media(
            session,
            reporter_id=user.user_id,
            village_id=village.id,
            segment_id=segment_uuid,
            landmark_id=landmark_uuid,
            lon=lon,
            lat=lat,
            issue_category=payload.issue_category.value,
            description=payload.description,
            landmark_text=payload.landmark_text,
            observed_at=observed_utc,
            now_utc=now_utc,
            media_slots=media_slots,
        )

        record = await self._repo.get_report_by_id(session, report_id)
        if record is None:
            raise NotFoundError("Created report could not be reloaded.")
        return await self._build_report_record(record, include_signed_urls=True)

    async def list_reports(
        self,
        session: AsyncSession,
        *,
        user: AuthenticatedUser,
        page: int,
        page_size: int,
        village_code: str | None = None,
        verification_status: HumanVerificationStatus | None = None,
    ) -> ReportListPayload:
        reporter_filter = (
            user.user_id if user.role not in _PRIVILEGED_REPORT_ROLES else None
        )
        rows, total_items = await self._repo.list_reports(
            session,
            page=page,
            page_size=page_size,
            reporter_id_filter=reporter_filter,
            village_code=village_code,
            verification_status=(
                verification_status.value if verification_status is not None else None
            ),
        )
        items = [await self._build_report_record(r, include_signed_urls=True) for r in rows]
        return ReportListPayload(
            items=items,
            pagination=build_pagination_meta(
                page=page, page_size=page_size, total_items=total_items
            ),
        )

    async def get_report(
        self,
        session: AsyncSession,
        *,
        user: AuthenticatedUser,
        report_id: uuid.UUID,
    ) -> ReportRecord:
        record = await self._repo.get_report_by_id(session, report_id)
        if record is None:
            raise NotFoundError(f"Report {report_id} was not found.")

        is_owner = record.reporter_id == user.user_id
        is_privileged = user.role in _PRIVILEGED_REPORT_ROLES
        if not (is_owner or is_privileged):
            raise ForbiddenError("You are not authorized to access this report.")

        return await self._build_report_record(record, include_signed_urls=True)
