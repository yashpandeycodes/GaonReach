"""Health check endpoint aligned with contracts/openapi.yaml getHealth."""

from __future__ import annotations

from fastapi import APIRouter, Request

from app.core.config import Settings, get_settings
from app.database.health import check_database_connectivity
from app.schemas.common import build_response_meta, format_utc_timestamp
from app.schemas.errors import ErrorResponse
from app.schemas.health import HealthPayload, HealthResponse, HealthStatus

router = APIRouter(tags=["System"])


@router.get(
    "/health",
    operation_id="getHealth",
    summary="Backend health check",
    description=(
        "Verify backend process readiness and truthful database connectivity via a bounded "
        "SELECT 1 check. Publicly accessible without authentication."
    ),
    response_model=HealthResponse,
    responses={
        503: {
            "description": "Service unavailable.",
            "model": ErrorResponse,
        }
    },
)
async def get_health(request: Request) -> HealthResponse:
    """Return service availability and real, bounded database connectivity status."""
    settings: Settings = getattr(request.app.state, "settings", None) or get_settings()
    db_engine = getattr(request.app.state, "db_engine", None)
    db_check = await check_database_connectivity(
        db_engine,
        timeout_seconds=float(settings.db_health_timeout),
    )
    overall_status: HealthStatus = (
        "degraded" if db_check.status == "unavailable" else "ok"
    )
    now_utc = format_utc_timestamp()
    payload = HealthPayload(
        status=overall_status,
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        database_status=db_check.status,
        timestamp=now_utc,
    )
    return HealthResponse(
        data=payload,
        meta=build_response_meta(request),
    )
