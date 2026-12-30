"""Health check endpoint aligned with contracts/openapi.yaml getHealth."""

from __future__ import annotations

from fastapi import APIRouter, Request

from app.core.config import Settings, get_settings
from app.schemas.common import build_response_meta, format_utc_timestamp
from app.schemas.errors import ErrorResponse
from app.schemas.health import DatabaseStatus, HealthPayload, HealthResponse

router = APIRouter(tags=["System"])


def _determine_database_status(settings: Settings) -> DatabaseStatus:
    """Report truthful database connectivity status without fabricating connections."""
    if settings.database_url is None:
        return "unconfigured"
    # Phase 1 does not initialize SQLAlchemy/PostGIS connections yet; never claim connected.
    return "unavailable"


@router.get(
    "/health",
    operation_id="getHealth",
    summary="Backend health check",
    description=(
        "Verify backend process readiness and truthful dependency configuration status. "
        "Publicly accessible without authentication."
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
    """Return service availability and truthful dependency status."""
    settings: Settings = getattr(request.app.state, "settings", None) or get_settings()
    db_status = _determine_database_status(settings)
    now_utc = format_utc_timestamp()
    payload = HealthPayload(
        status="ok",
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        database_status=db_status,
        timestamp=now_utc,
    )
    return HealthResponse(
        data=payload,
        meta=build_response_meta(request),
    )
