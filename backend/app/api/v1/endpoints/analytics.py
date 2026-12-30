"""Infrastructure bottleneck and village administration analytics endpoints."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Path, Query, Request, Response

from app.api.dependencies.auth import require_administrator
from app.api.v1.endpoints.routing import _resolve_optional_caller
from app.core.config import Settings, get_settings
from app.core.exceptions import ErrorCode, ServiceUnavailableError
from app.schemas.analytics import AnalyticsResponse, BottleneckResponse
from app.schemas.common import build_response_meta
from app.schemas.errors import ErrorResponse
from app.schemas.villages import SCENARIO_ID_PATTERN, VILLAGE_ID_PATTERN
from app.services.analytics import AnalyticsService
from app.services.auth import AuthenticatedUser

router = APIRouter(tags=["Analytics"])

VillageIdParam = Annotated[
    str,
    Path(pattern=VILLAGE_ID_PATTERN, description="Stable village identifier (e.g. V-001)."),
]


def _resolve_service(request: Request) -> tuple[AnalyticsService, Any]:
    settings: Settings = getattr(request.app.state, "settings", None) or get_settings()
    session_factory = getattr(request.app.state, "db_sessionmaker", None)
    if session_factory is None:
        raise ServiceUnavailableError(
            "Database session is not configured.",
            code=ErrorCode.DATABASE_UNAVAILABLE,
        )
    return AnalyticsService(settings=settings), session_factory


@router.get(
    "/villages/{id}/bottlenecks",
    operation_id="getVillageBottlenecks",
    summary="Identify village connectivity bottlenecks",
    description=(
        "Compute structural bridge segments, articulation junctions, and facility isolations via "
        "Member 4 InfrastructureEngine. Public callers receive aggregate counts and redacted non-synthetic nodes."
    ),
    response_model=BottleneckResponse,
    responses={
        401: {"description": "Invalid credentials supplied.", "model": ErrorResponse},
        403: {"description": "Forbidden access.", "model": ErrorResponse},
        404: {"description": "Village or scenario not found.", "model": ErrorResponse},
        422: {"description": "Validation error.", "model": ErrorResponse},
        503: {"description": "Routing infrastructure engine or database unavailable.", "model": ErrorResponse},
    },
)
async def get_village_bottlenecks(
    request: Request,
    response: Response,
    id: VillageIdParam,
    scenario_id: Annotated[str | None, Query(pattern=SCENARIO_ID_PATTERN)] = None,
) -> BottleneckResponse:
    service, session_factory = _resolve_service(request)
    caller, _had_auth = await _resolve_optional_caller(request, session_factory=session_factory)
    result, is_sensitive = await service.get_village_bottlenecks(
        session_factory=session_factory,
        village_code=id,
        scenario_id=scenario_id,
        caller=caller,
    )
    if is_sensitive:
        response.headers["Cache-Control"] = "no-store"
        response.headers["Pragma"] = "no-cache"
    return BottleneckResponse(data=result, meta=build_response_meta(request))


@router.get(
    "/villages/{id}/analytics",
    operation_id="getVillageAnalytics",
    summary="Retrieve Panchayat administration analytics",
    description=(
        "Aggregate village road conditions, citizen report workflow states, observation freshness, "
        "and Member 4 bottleneck/facility accessibility metrics. Restricted to active administrators."
    ),
    response_model=AnalyticsResponse,
    responses={
        401: {"description": "Missing or invalid Bearer token.", "model": ErrorResponse},
        403: {"description": "Caller is not an active administrator.", "model": ErrorResponse},
        404: {"description": "Village not found.", "model": ErrorResponse},
        422: {"description": "Validation error.", "model": ErrorResponse},
        503: {"description": "Routing infrastructure engine or database unavailable.", "model": ErrorResponse},
    },
)
async def get_village_analytics(
    request: Request,
    response: Response,
    id: VillageIdParam,
    _administrator: AuthenticatedUser = Depends(require_administrator),
) -> AnalyticsResponse:
    service, session_factory = _resolve_service(request)
    result = await service.get_village_analytics(
        session_factory=session_factory,
        village_code=id,
    )
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    return AnalyticsResponse(data=result, meta=build_response_meta(request))
