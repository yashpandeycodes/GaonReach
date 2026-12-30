"""Emergency routing and handover endpoints aligned with contracts/openapi.yaml."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request, Response

from app.api.dependencies.auth import _resolve_auth_service
from app.core.config import Settings, get_settings
from app.core.exceptions import ErrorCode, ServiceUnavailableError, UnauthenticatedError
from app.database.session import session_scope
from app.schemas.common import build_response_meta
from app.schemas.errors import ErrorResponse
from app.schemas.routing import (
    HandoverRequest,
    HandoverResponse,
    RouteCalculateRequest,
    RouteCalculateResponse,
)
from app.services.auth import AuthenticatedUser
from app.services.routing import RoutingService

router = APIRouter(tags=["Routing"])


async def _resolve_optional_caller(
    request: Request,
    *,
    session_factory: Any,
) -> tuple[AuthenticatedUser | None, bool]:
    auth_headers = request.headers.getlist("authorization")
    if not auth_headers:
        return None, False
    if len(auth_headers) > 1:
        raise UnauthenticatedError("Duplicate Authorization headers are not permitted.")
    raw = auth_headers[0].strip()
    parts = raw.split(None, 1)
    if len(parts) < 2 or parts[0].lower() != "bearer" or not parts[1].strip():
        raise UnauthenticatedError("Invalid Authorization Bearer header.")
    token = parts[1].strip()
    auth_service = _resolve_auth_service(request)
    identity = await auth_service.verify_token(token)
    async with session_scope(session_factory) as db_session:
        user = await auth_service.resolve_user_from_identity(identity, db_session)
    return user, True


def _resolve_service(request: Request) -> tuple[RoutingService, Any]:
    settings: Settings = getattr(request.app.state, "settings", None) or get_settings()
    session_factory = getattr(request.app.state, "db_sessionmaker", None)
    if session_factory is None:
        raise ServiceUnavailableError(
            "Database session is not configured.",
            code=ErrorCode.DATABASE_UNAVAILABLE,
        )
    return RoutingService(settings=settings), session_factory


@router.post(
    "/routes/calculate",
    operation_id="calculateRoute",
    summary="Calculate vehicle-aware route alternatives",
    description=(
        "Assemble authoritative village PostGIS road network and evidence, invoke Member 4 routing, "
        "and return canonical routes/alternatives/handover outcomes. Restricted non-synthetic residential "
        "endpoints require emergency_responder or administrator."
    ),
    response_model=RouteCalculateResponse,
    responses={
        401: {"description": "Authentication required for restricted residential routing.", "model": ErrorResponse},
        403: {"description": "Caller lacks role for restricted residential routing.", "model": ErrorResponse},
        404: {"description": "Village, node, or segment not found.", "model": ErrorResponse},
        422: {"description": "Validation error or same_location endpoint pending contract.", "model": ErrorResponse},
        503: {"description": "Routing engine or database unavailable.", "model": ErrorResponse},
    },
)
async def calculate_route(
    request: Request,
    response: Response,
    body: RouteCalculateRequest,
) -> RouteCalculateResponse:
    service, session_factory = _resolve_service(request)
    caller, had_auth = await _resolve_optional_caller(request, session_factory=session_factory)
    result, is_restricted = await service.calculate_route(
        session_factory=session_factory,
        payload=body,
        caller=caller,
        had_auth_header=had_auth,
    )
    if is_restricted:
        response.headers["Cache-Control"] = "no-store"
        response.headers["Pragma"] = "no-cache"
    return RouteCalculateResponse(data=result, meta=build_response_meta(request))


@router.post(
    "/routes/handover",
    operation_id="calculateHandoverPoint",
    summary="Compute emergency handover point",
    description=(
        "Identify the furthest reachable verified handover node when direct vehicle access fails. "
        "Restricted non-synthetic residential queries require emergency_responder or administrator."
    ),
    response_model=HandoverResponse,
    responses={
        401: {"description": "Authentication required for restricted residential handover.", "model": ErrorResponse},
        403: {"description": "Caller lacks role for restricted residential handover.", "model": ErrorResponse},
        404: {"description": "Village, node, or segment not found.", "model": ErrorResponse},
        422: {"description": "Validation error.", "model": ErrorResponse},
        503: {"description": "Routing engine or database unavailable.", "model": ErrorResponse},
    },
)
async def calculate_handover_point(
    request: Request,
    response: Response,
    body: HandoverRequest,
) -> HandoverResponse:
    service, session_factory = _resolve_service(request)
    caller, had_auth = await _resolve_optional_caller(request, session_factory=session_factory)
    result, is_restricted = await service.calculate_handover(
        session_factory=session_factory,
        payload=body,
        caller=caller,
        had_auth_header=had_auth,
    )
    if is_restricted:
        response.headers["Cache-Control"] = "no-store"
        response.headers["Pragma"] = "no-cache"
    return HandoverResponse(data=result, meta=build_response_meta(request))
