"""Monsoon Reachability Simulator endpoints aligned with contracts/openapi.yaml."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Query, Request, Response

from app.api.v1.endpoints.routing import _resolve_optional_caller
from app.core.config import Settings, get_settings
from app.core.exceptions import ErrorCode, ServiceUnavailableError
from app.schemas.common import build_response_meta
from app.schemas.errors import ErrorResponse
from app.schemas.simulations import (
    ScenarioListResponse,
    SimulationRequest,
    SimulationResponse,
)
from app.schemas.villages import VILLAGE_ID_PATTERN
from app.services.routing import RoutingService

router = APIRouter(tags=["Simulations"])


def _resolve_service(request: Request) -> tuple[RoutingService, Any]:
    settings: Settings = getattr(request.app.state, "settings", None) or get_settings()
    session_factory = getattr(request.app.state, "db_sessionmaker", None)
    if session_factory is None:
        raise ServiceUnavailableError(
            "Database session is not configured.",
            code=ErrorCode.DATABASE_UNAVAILABLE,
        )
    return RoutingService(settings=settings), session_factory


@router.get(
    "/simulations/scenarios",
    operation_id="listSimulationScenarios",
    summary="List Monsoon Reachability Simulator scenarios",
    description=(
        "Retrieve authoritative SC-001..SC-005 demo scenarios for a village without inserting "
        "simulation history records."
    ),
    response_model=ScenarioListResponse,
    responses={
        404: {"description": "Village not found.", "model": ErrorResponse},
        422: {"description": "Validation error.", "model": ErrorResponse},
        503: {"description": "Scenario definitions or database unavailable.", "model": ErrorResponse},
    },
)
async def list_simulation_scenarios(
    request: Request,
    village_id: Annotated[str, Query(pattern=VILLAGE_ID_PATTERN, description="Village identifier (e.g. V-001).")],
) -> ScenarioListResponse:
    service, session_factory = _resolve_service(request)
    payload = await service.list_scenarios(
        session_factory=session_factory,
        village_code=village_id,
    )
    return ScenarioListResponse(data=payload, meta=build_response_meta(request))


@router.post(
    "/simulations/monsoon",
    operation_id="runMonsoonSimulation",
    summary="Run Monsoon Reachability Simulator",
    description=(
        "Apply isolated non-destructive monsoon scenario overlays using Member 4 MonsoonSimulator "
        "without mutating live road records. Preserves simulated provenance and synthetic severity indices."
    ),
    response_model=SimulationResponse,
    responses={
        401: {"description": "Authentication required for restricted residential simulation.", "model": ErrorResponse},
        403: {"description": "Caller lacks role for restricted residential simulation.", "model": ErrorResponse},
        404: {"description": "Village, scenario, or segment not found.", "model": ErrorResponse},
        422: {"description": "Validation error.", "model": ErrorResponse},
        503: {"description": "Routing simulator or database unavailable.", "model": ErrorResponse},
    },
)
async def run_monsoon_simulation(
    request: Request,
    response: Response,
    body: SimulationRequest,
) -> SimulationResponse:
    service, session_factory = _resolve_service(request)
    caller, had_auth = await _resolve_optional_caller(request, session_factory=session_factory)
    result, is_restricted = await service.run_monsoon_simulation(
        session_factory=session_factory,
        payload=body,
        caller=caller,
        had_auth_header=had_auth,
    )
    if is_restricted:
        response.headers["Cache-Control"] = "no-store"
        response.headers["Pragma"] = "no-cache"
    return SimulationResponse(data=result, meta=build_response_meta(request))
