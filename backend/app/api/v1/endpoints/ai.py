"""AI intelligence endpoints (Vision, Voice, Passability) aligned with contracts/openapi.yaml."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response

from app.api.dependencies.auth import (
    get_current_active_user,
    require_responder_or_administrator,
)
from app.core.config import Settings, get_settings
from app.core.exceptions import ErrorCode, ServiceUnavailableError
from app.integrations.supabase_storage import SupabaseStorageClient
from app.schemas.ai import (
    PassabilityRequest,
    PassabilityResponse,
    VisionAnalysisRequest,
    VisionAnalysisResponse,
    VoiceAnalysisRequest,
    VoiceAnalysisResponse,
)
from app.schemas.common import build_response_meta
from app.schemas.errors import ErrorResponse
from app.services.ai import AIService
from app.services.auth import AuthenticatedUser

router = APIRouter(tags=["AI Intelligence"])


def _resolve_service(request: Request) -> tuple[AIService, object]:
    settings: Settings = getattr(request.app.state, "settings", None) or get_settings()
    storage_client: SupabaseStorageClient | None = getattr(
        request.app.state, "supabase_storage_client", None
    )
    session_factory = getattr(request.app.state, "db_sessionmaker", None)
    if session_factory is None:
        raise ServiceUnavailableError(
            "Database session is not configured.",
            code=ErrorCode.DATABASE_UNAVAILABLE,
        )
    return AIService(settings=settings, storage_client=storage_client), session_factory


@router.post(
    "/ai/vision",
    operation_id="analyzeRoadImage",
    summary="Analyze road photograph",
    description=(
        "Invoke Member 3 vision pipeline on an authorized private report image upload. "
        "Requires report owner, emergency_responder, or administrator."
    ),
    response_model=VisionAnalysisResponse,
    responses={
        401: {"description": "Missing or invalid Bearer token.", "model": ErrorResponse},
        403: {"description": "Forbidden account or media ownership mismatch.", "model": ErrorResponse},
        404: {"description": "Village, segment, report, or media not found.", "model": ErrorResponse},
        409: {"description": "Media unattached/incompatible or analysis already pending.", "model": ErrorResponse},
        422: {"description": "Validation error.", "model": ErrorResponse},
        503: {"description": "AI module or storage unavailable.", "model": ErrorResponse},
    },
)
async def analyze_road_image(
    request: Request,
    response: Response,
    body: VisionAnalysisRequest,
    current_user: AuthenticatedUser = Depends(get_current_active_user),
) -> VisionAnalysisResponse:
    service, session_factory = _resolve_service(request)
    result = await service.analyze_vision(
        session_factory=session_factory,  # type: ignore[arg-type]
        user=current_user,
        payload=body,
    )
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    return VisionAnalysisResponse(data=result, meta=build_response_meta(request))


@router.post(
    "/ai/voice",
    operation_id="analyzeVoiceReport",
    summary="Process local-language voice report",
    description=(
        "Invoke Member 3 speech transcription and entity extraction on an authorized private voice upload. "
        "Transcripts remain private to authorized report owners and privileged responders."
    ),
    response_model=VoiceAnalysisResponse,
    responses={
        401: {"description": "Missing or invalid Bearer token.", "model": ErrorResponse},
        403: {"description": "Forbidden account or media ownership mismatch.", "model": ErrorResponse},
        404: {"description": "Village, report, or media not found.", "model": ErrorResponse},
        409: {"description": "Media unattached/incompatible or analysis already pending.", "model": ErrorResponse},
        422: {"description": "Validation error.", "model": ErrorResponse},
        503: {"description": "AI module or storage unavailable.", "model": ErrorResponse},
    },
)
async def analyze_voice_report(
    request: Request,
    response: Response,
    body: VoiceAnalysisRequest,
    current_user: AuthenticatedUser = Depends(get_current_active_user),
) -> VoiceAnalysisResponse:
    service, session_factory = _resolve_service(request)
    result = await service.analyze_voice(
        session_factory=session_factory,  # type: ignore[arg-type]
        user=current_user,
        payload=body,
    )
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    return VoiceAnalysisResponse(data=result, meta=build_response_meta(request))


@router.post(
    "/ai/passability",
    operation_id="estimateVehiclePassability",
    summary="Estimate vehicle-specific road passability",
    description=(
        "Invoke Member 3 passability and evidence evaluation on a segment using authoritative "
        "database records. Restricted to emergency_responder or administrator."
    ),
    response_model=PassabilityResponse,
    responses={
        401: {"description": "Missing or invalid Bearer token.", "model": ErrorResponse},
        403: {"description": "Caller lacks emergency_responder or administrator role.", "model": ErrorResponse},
        404: {"description": "Village, segment, observation, or report not found.", "model": ErrorResponse},
        422: {"description": "Validation error.", "model": ErrorResponse},
        503: {"description": "AI module or database unavailable.", "model": ErrorResponse},
    },
)
async def estimate_vehicle_passability(
    request: Request,
    body: PassabilityRequest,
    _authorized_user: AuthenticatedUser = Depends(require_responder_or_administrator),
) -> PassabilityResponse:
    service, session_factory = _resolve_service(request)
    result = await service.estimate_passability(
        session_factory=session_factory,  # type: ignore[arg-type]
        payload=body,
    )
    return PassabilityResponse(data=result, meta=build_response_meta(request))
