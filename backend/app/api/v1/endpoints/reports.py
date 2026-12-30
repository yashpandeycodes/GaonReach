"""Private media upload and citizen report endpoints aligned with contracts/openapi.yaml."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Path, Query, Request, Response, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import get_current_active_user
from app.core.config import Settings, get_settings
from app.core.exceptions import ErrorCode, ServiceUnavailableError
from app.database.session import get_db_session
from app.integrations.supabase_storage import SupabaseStorageClient
from app.models.enums import HumanVerificationStatus, MediaKind
from app.schemas.common import build_response_meta
from app.schemas.errors import ErrorResponse
from app.schemas.reports import (
    MediaUploadResponse,
    ReportCreateRequest,
    ReportDetailResponse,
    ReportListResponse,
)
from app.schemas.villages import VILLAGE_ID_PATTERN
from app.services.auth import AuthenticatedUser
from app.services.media import MediaService
from app.services.report import ReportService

router = APIRouter(tags=["Reports"])


def _get_storage_client(request: Request) -> SupabaseStorageClient | None:
    return getattr(request.app.state, "supabase_storage_client", None)


def _get_settings(request: Request) -> Settings:
    return getattr(request.app.state, "settings", None) or get_settings()


@router.post(
    "/reports/media",
    operation_id="uploadReportMedia",
    status_code=status.HTTP_201_CREATED,
    summary="Upload road photograph or voice recording",
    description=(
        "Multipart/form-data temporary private media upload step backed by Supabase Storage. "
        "Binds uploaded_by from the authenticated caller, hides internal storage paths, and sets "
        "attachment_status='unattached' with an expiration TTL."
    ),
    response_model=MediaUploadResponse,
    responses={
        401: {"description": "Missing or invalid Bearer token.", "model": ErrorResponse},
        403: {"description": "Inactive/suspended account.", "model": ErrorResponse},
        404: {"description": "Target village not found.", "model": ErrorResponse},
        413: {"description": "File exceeds 10 MiB limit.", "model": ErrorResponse},
        415: {"description": "Unsupported media MIME or mismatched content.", "model": ErrorResponse},
        422: {"description": "Validation error.", "model": ErrorResponse},
        503: {"description": "Storage or database unavailable.", "model": ErrorResponse},
    },
)
async def upload_report_media(
    request: Request,
    response: Response,
    media_type: Annotated[MediaKind, Form()],
    village_id: Annotated[str, Form(pattern=VILLAGE_ID_PATTERN)],
    file: Annotated[UploadFile, File()],
    current_user: AuthenticatedUser = Depends(get_current_active_user),
) -> MediaUploadResponse:
    settings = _get_settings(request)
    storage_client = _get_storage_client(request)
    if storage_client is None or not storage_client.is_configured:
        raise ServiceUnavailableError(
            "Private media storage service is not configured.",
            code=ErrorCode.DATABASE_UNAVAILABLE,
        )
    session_factory = getattr(request.app.state, "db_sessionmaker", None)
    if session_factory is None:
        raise ServiceUnavailableError(
            "Database session is not configured.",
            code=ErrorCode.DATABASE_UNAVAILABLE,
        )

    service = MediaService(settings=settings, storage_client=storage_client)
    record = await service.upload_temporary_media(
        user=current_user,
        village_code=village_id,
        media_type=media_type,
        upload=file,
        session_factory=session_factory,
    )
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    return MediaUploadResponse(data=record, meta=build_response_meta(request))


@router.post(
    "/reports",
    operation_id="createReport",
    status_code=status.HTTP_201_CREATED,
    summary="Submit citizen road-condition report",
    description=(
        "Persist a community road-condition report with GPS coordinates, optional segment/landmark, "
        "and atomic attachment of authenticated user's uploaded media references."
    ),
    response_model=ReportDetailResponse,
    responses={
        401: {"description": "Missing or invalid Bearer token.", "model": ErrorResponse},
        403: {"description": "Forbidden account or foreign media ownership.", "model": ErrorResponse},
        404: {"description": "Village, segment, landmark, or media not found.", "model": ErrorResponse},
        409: {"description": "Media replay, expiration, or village/type conflict.", "model": ErrorResponse},
        422: {"description": "Validation error.", "model": ErrorResponse},
        503: {"description": "Database service unavailable.", "model": ErrorResponse},
    },
)
async def create_report(
    request: Request,
    response: Response,
    body: ReportCreateRequest,
    current_user: AuthenticatedUser = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db_session),
) -> ReportDetailResponse:
    service = ReportService(
        settings=_get_settings(request),
        storage_client=_get_storage_client(request),
    )
    record = await service.create_report(db, user=current_user, payload=body)
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    return ReportDetailResponse(data=record, meta=build_response_meta(request))


@router.get(
    "/reports",
    operation_id="listReports",
    summary="List road-condition reports",
    description=(
        "Retrieve paginated road reports. Citizens receive only their own submissions; "
        "emergency responders and administrators receive scoped reports across villages."
    ),
    response_model=ReportListResponse,
    responses={
        401: {"description": "Missing or invalid Bearer token.", "model": ErrorResponse},
        403: {"description": "Inactive/suspended account.", "model": ErrorResponse},
        422: {"description": "Validation error.", "model": ErrorResponse},
        503: {"description": "Database service unavailable.", "model": ErrorResponse},
    },
)
async def list_reports(
    request: Request,
    response: Response,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    village_id: str | None = Query(default=None, pattern=VILLAGE_ID_PATTERN),
    verification_status: HumanVerificationStatus | None = Query(default=None),
    current_user: AuthenticatedUser = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db_session),
) -> ReportListResponse:
    service = ReportService(
        settings=_get_settings(request),
        storage_client=_get_storage_client(request),
    )
    payload = await service.list_reports(
        db,
        user=current_user,
        page=page,
        page_size=page_size,
        village_code=village_id,
        verification_status=verification_status,
    )
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    return ReportListResponse(data=payload, meta=build_response_meta(request))


@router.get(
    "/reports/{id}",
    operation_id="getReport",
    summary="Retrieve report details",
    description=(
        "Retrieve full report record including AI summary and time-limited signed media references. "
        "Accessible strictly to the report owner, emergency_responder, or administrator."
    ),
    response_model=ReportDetailResponse,
    responses={
        401: {"description": "Missing or invalid Bearer token.", "model": ErrorResponse},
        403: {"description": "Caller is neither the report owner nor a privileged role.", "model": ErrorResponse},
        404: {"description": "Report not found.", "model": ErrorResponse},
        422: {"description": "Validation error.", "model": ErrorResponse},
        503: {"description": "Database service unavailable.", "model": ErrorResponse},
    },
)
async def get_report(
    request: Request,
    response: Response,
    id: Annotated[uuid.UUID, Path(description="UUID of the citizen road report.")],
    current_user: AuthenticatedUser = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db_session),
) -> ReportDetailResponse:
    service = ReportService(
        settings=_get_settings(request),
        storage_client=_get_storage_client(request),
    )
    record = await service.get_report(db, user=current_user, report_id=id)
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    return ReportDetailResponse(data=record, meta=build_response_meta(request))
