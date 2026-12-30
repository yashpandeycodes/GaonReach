"""Village and GIS spatial API endpoints aligned with contracts/openapi.yaml."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import (
    _resolve_auth_service,
    extract_bearer_token,
    require_responder_or_administrator,
)
from app.core.exceptions import ErrorCode, ForbiddenError, ServiceUnavailableError
from app.database.session import get_db_session
from app.models.enums import ProfileStatus, RoadCondition, UserRole
from app.schemas.common import build_response_meta
from app.schemas.errors import ErrorResponse
from app.schemas.villages import (
    SEGMENT_ID_PATTERN,
    VILLAGE_ID_PATTERN,
    VillageDetailResponse,
    VillageFacilitiesResponse,
    VillageLandmarksResponse,
    VillageListResponse,
    VillageNodesResponse,
    VillageObservationsResponse,
    VillageResidentialAccessResponse,
    VillageRoadsResponse,
)
from app.services.auth import AuthenticatedUser
from app.services.village import VillageService

router = APIRouter(tags=["Villages"])
_village_service = VillageService()

VillageIdParam = Annotated[str, Path(pattern=VILLAGE_ID_PATTERN, description="Stable village identifier (e.g. V-001).")]


@router.get(
    "/villages",
    operation_id="listVillages",
    summary="List available villages",
    description="Retrieve paginated village metadata for pilot selection. Publicly accessible.",
    response_model=VillageListResponse,
    responses={422: {"description": "Validation error.", "model": ErrorResponse}},
)
async def list_villages(
    request: Request,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db_session),
) -> VillageListResponse:
    payload = await _village_service.list_villages(db, page=page, page_size=page_size)
    return VillageListResponse(data=payload, meta=build_response_meta(request))


@router.get(
    "/villages/{id}",
    operation_id="getVillage",
    summary="Retrieve village metadata",
    description="Retrieve bounding box, center coordinate, provenance, and summary counts for a village.",
    response_model=VillageDetailResponse,
    responses={
        404: {"description": "Village not found.", "model": ErrorResponse},
        422: {"description": "Validation error.", "model": ErrorResponse},
    },
)
async def get_village(
    request: Request,
    id: VillageIdParam,
    db: AsyncSession = Depends(get_db_session),
) -> VillageDetailResponse:
    payload = await _village_service.get_village(db, village_code=id)
    return VillageDetailResponse(data=payload, meta=build_response_meta(request))


@router.get(
    "/villages/{id}/nodes",
    operation_id="listVillageNodes",
    summary="Retrieve village topological nodes",
    description=(
        "Public callers receive public road-network nodes (excluding residential_access nodes on "
        "non-synthetic villages). Requesting include_residential=true on non-synthetic villages "
        "requires an authenticated active emergency_responder or administrator."
    ),
    response_model=VillageNodesResponse,
    responses={
        401: {"description": "Authentication required for restricted nodes.", "model": ErrorResponse},
        403: {"description": "Insufficient role for restricted nodes.", "model": ErrorResponse},
        404: {"description": "Village not found.", "model": ErrorResponse},
        422: {"description": "Validation error.", "model": ErrorResponse},
    },
)
async def list_village_nodes(
    request: Request,
    response: Response,
    id: VillageIdParam,
    include_residential: bool = Query(default=False),
    db: AsyncSession = Depends(get_db_session),
) -> VillageNodesResponse:
    village = await _village_service.get_village_identity_or_404(db, id)
    if include_residential and not village.is_synthetic:
        # Release any active read transaction before remote Supabase verification
        await db.rollback()
        token = extract_bearer_token(request, None)
        auth_service = _resolve_auth_service(request)
        identity = await auth_service.verify_token(token)
        session_factory = getattr(request.app.state, "db_sessionmaker", None)
        if session_factory is None:
            raise ServiceUnavailableError(
                "Database session is not configured.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            )
        user = await auth_service.resolve_user_from_identity(identity, db)
        if user.status != ProfileStatus.ACTIVE:
            raise ForbiddenError("This account is not active.")
        if user.role not in {UserRole.EMERGENCY_RESPONDER, UserRole.ADMINISTRATOR}:
            raise ForbiddenError("You do not have permission for this action.")
        response.headers["Cache-Control"] = "no-store"
        response.headers["Pragma"] = "no-cache"

    payload = await _village_service.list_nodes(
        db,
        village=village,
        include_residential=include_residential,
    )
    return VillageNodesResponse(data=payload, meta=build_response_meta(request))


@router.get(
    "/villages/{id}/roads",
    operation_id="listVillageRoads",
    summary="Retrieve village road segments",
    description="Retrieve WGS84 GeoJSON LineString road segments, attributes, baseline condition, and critical segment IDs.",
    response_model=VillageRoadsResponse,
    responses={
        404: {"description": "Village not found.", "model": ErrorResponse},
        422: {"description": "Validation error.", "model": ErrorResponse},
    },
)
async def list_village_roads(
    request: Request,
    id: VillageIdParam,
    condition: RoadCondition | None = Query(default=None),
    db: AsyncSession = Depends(get_db_session),
) -> VillageRoadsResponse:
    payload = await _village_service.list_roads(
        db, village_code=id, condition=condition
    )
    return VillageRoadsResponse(data=payload, meta=build_response_meta(request))


@router.get(
    "/villages/{id}/facilities",
    operation_id="listVillageFacilities",
    summary="Retrieve essential village facilities",
    description="Retrieve essential destinations (health centre, school, emergency assembly) with access node linkage.",
    response_model=VillageFacilitiesResponse,
    responses={
        404: {"description": "Village not found.", "model": ErrorResponse},
        422: {"description": "Validation error.", "model": ErrorResponse},
    },
)
async def list_village_facilities(
    request: Request,
    id: VillageIdParam,
    db: AsyncSession = Depends(get_db_session),
) -> VillageFacilitiesResponse:
    payload = await _village_service.list_facilities(db, village_code=id)
    return VillageFacilitiesResponse(data=payload, meta=build_response_meta(request))


@router.get(
    "/villages/{id}/landmarks",
    operation_id="listVillageLandmarks",
    summary="Retrieve village landmarks",
    description="Retrieve village landmarks including local and Hindi aliases.",
    response_model=VillageLandmarksResponse,
    responses={
        404: {"description": "Village not found.", "model": ErrorResponse},
        422: {"description": "Validation error.", "model": ErrorResponse},
    },
)
async def list_village_landmarks(
    request: Request,
    id: VillageIdParam,
    db: AsyncSession = Depends(get_db_session),
) -> VillageLandmarksResponse:
    payload = await _village_service.list_landmarks(db, village_code=id)
    return VillageLandmarksResponse(data=payload, meta=build_response_meta(request))


@router.get(
    "/villages/{id}/residential-access",
    operation_id="listVillageResidentialAccess",
    summary="Retrieve anonymous residential access points",
    description="Restricted to authenticated active emergency_responder or administrator callers.",
    response_model=VillageResidentialAccessResponse,
    responses={
        401: {"description": "Missing or invalid Bearer token.", "model": ErrorResponse},
        403: {"description": "Caller lacks emergency_responder or administrator role.", "model": ErrorResponse},
        404: {"description": "Village not found.", "model": ErrorResponse},
        422: {"description": "Validation error.", "model": ErrorResponse},
    },
)
async def list_village_residential_access(
    request: Request,
    response: Response,
    id: VillageIdParam,
    _authorized_user: AuthenticatedUser = Depends(require_responder_or_administrator),
    db: AsyncSession = Depends(get_db_session),
) -> VillageResidentialAccessResponse:
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    payload = await _village_service.list_residential_access(db, village_code=id)
    return VillageResidentialAccessResponse(data=payload, meta=build_response_meta(request))


@router.get(
    "/villages/{id}/observations",
    operation_id="listVillageObservations",
    summary="Retrieve sanitized current road observations",
    description="Retrieve sanitized public road observations and freshness metadata without private reporter/media/household info.",
    response_model=VillageObservationsResponse,
    responses={
        404: {"description": "Village not found.", "model": ErrorResponse},
        422: {"description": "Validation error.", "model": ErrorResponse},
    },
)
async def list_village_observations(
    request: Request,
    id: VillageIdParam,
    segment_id: str | None = Query(default=None, pattern=SEGMENT_ID_PATTERN),
    db: AsyncSession = Depends(get_db_session),
) -> VillageObservationsResponse:
    payload = await _village_service.list_observations(
        db, village_code=id, segment_code=segment_id
    )
    return VillageObservationsResponse(data=payload, meta=build_response_meta(request))
