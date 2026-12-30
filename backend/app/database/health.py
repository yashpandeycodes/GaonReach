"""Bounded, read-only database and PostGIS diagnostic checks."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from typing import Literal

from sqlalchemy import text
from sqlalchemy.exc import ArgumentError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine

from app.core.logging import LOGGER_NAME
from app.schemas.health import DatabaseStatus

logger = logging.getLogger(LOGGER_NAME)

DiagnosticCategory = Literal[
    "unconfigured",
    "connected",
    "timeout",
    "ssl_error",
    "invalid_config",
    "event_loop_incompatible",
    "unavailable",
]


@dataclass(frozen=True, slots=True)
class DatabaseCheckResult:
    """Sanitized result of a lightweight SELECT 1 connectivity probe."""

    status: DatabaseStatus
    category: DiagnosticCategory


@dataclass(frozen=True, slots=True)
class PostGISCheckResult:
    """Sanitized result of read-only PostGIS extension and spatial function verification."""

    postgis_installed: bool
    extension_name: str | None
    extension_version: str | None
    extension_schema: str | None
    postgis_version_output: str | None
    spatial_query_output: str | None
    spatial_query_passed: bool
    ssl_active: bool | None


def _classify_db_exception(exc: Exception) -> DiagnosticCategory:
    """Map database exceptions into safe diagnostic categories without leaking URLs."""
    if isinstance(exc, (TimeoutError, asyncio.TimeoutError)):
        return "timeout"
    if isinstance(exc, (ArgumentError, ValueError)):
        return "invalid_config"

    exc_type_name = type(exc).__name__.lower()
    # Inspect exception message only to classify SSL vs generic connectivity without logging it
    raw_msg = str(exc).lower()
    if (
        "ssl" in exc_type_name
        or "ssl" in raw_msg
        or "certificate" in raw_msg
        or "verify-full" in raw_msg
    ):
        return "ssl_error"
    if "proactoreventloop" in raw_msg:
        return "event_loop_incompatible"
    if "timeout" in exc_type_name or "timed out" in raw_msg:
        return "timeout"
    return "unavailable"


async def check_database_connectivity(
    engine: AsyncEngine | None,
    *,
    timeout_seconds: float = 5.0,
) -> DatabaseCheckResult:
    """Execute a bounded read-only SELECT 1 check against the configured AsyncEngine."""
    if engine is None:
        return DatabaseCheckResult(status="unconfigured", category="unconfigured")

    try:
        async with asyncio.timeout(timeout_seconds):
            async with engine.connect() as conn:
                result = await conn.execute(text("SELECT 1"))
                scalar = result.scalar_one_or_none()
                if scalar != 1:
                    logger.warning(
                        "Database health check returned unexpected SELECT 1 result",
                        extra={"event": "db_health_check", "category": "unavailable"},
                    )
                    return DatabaseCheckResult(
                        status="unavailable", category="unavailable"
                    )
        return DatabaseCheckResult(status="connected", category="connected")
    except (TimeoutError, asyncio.TimeoutError, SQLAlchemyError, OSError, ValueError) as exc:
        category = _classify_db_exception(exc)
        logger.warning(
            "Database health check failed",
            extra={
                "event": "db_health_check",
                "category": category,
                "error_type": type(exc).__name__,
            },
        )
        return DatabaseCheckResult(status="unavailable", category=category)


async def check_postgis_status(
    engine: AsyncEngine,
    *,
    timeout_seconds: float = 10.0,
) -> PostGISCheckResult:
    """Run read-only PostGIS extension and schema-qualified spatial verification queries."""
    async with asyncio.timeout(timeout_seconds):
        async with engine.connect() as conn:
            ext_row = (
                await conn.execute(
                    text(
                        """
                        SELECT
                            extname,
                            extversion,
                            extnamespace::regnamespace::text AS schema_name
                        FROM pg_extension
                        WHERE extname = 'postgis';
                        """
                    )
                )
            ).mappings().first()

            if ext_row is None:
                return PostGISCheckResult(
                    postgis_installed=False,
                    extension_name=None,
                    extension_version=None,
                    extension_schema=None,
                    postgis_version_output=None,
                    spatial_query_output=None,
                    spatial_query_passed=False,
                    ssl_active=None,
                )

            postgis_ver = (
                await conn.execute(text("SELECT extensions.PostGIS_Version();"))
            ).scalar_one_or_none()

            spatial_wkt = (
                await conn.execute(
                    text(
                        """
                        SELECT extensions.ST_AsText(
                            extensions.ST_SetSRID(
                                extensions.ST_MakePoint(85.8259, 20.2938),
                                4326
                            )
                        ) AS village_location;
                        """
                    )
                )
            ).scalar_one_or_none()

            ssl_active: bool | None = None
            try:
                raw_conn = await conn.get_raw_connection()
                drv_conn = getattr(raw_conn, "driver_connection", None)
                pgconn = getattr(drv_conn, "pgconn", None)
                if pgconn is not None and hasattr(pgconn, "ssl_in_use"):
                    ssl_active = bool(pgconn.ssl_in_use)
            except Exception:
                ssl_active = None

            if ssl_active is None:
                try:
                    ssl_val = (
                        await conn.execute(
                            text(
                                "SELECT ssl FROM pg_stat_ssl WHERE pid = pg_backend_pid();"
                            )
                        )
                    ).scalar_one_or_none()
                    if isinstance(ssl_val, bool):
                        ssl_active = ssl_val
                except SQLAlchemyError:
                    ssl_active = None

            return PostGISCheckResult(
                postgis_installed=True,
                extension_name=str(ext_row["extname"]),
                extension_version=str(ext_row["extversion"]),
                extension_schema=str(ext_row["schema_name"]),
                postgis_version_output=str(postgis_ver) if postgis_ver else None,
                spatial_query_output=str(spatial_wkt) if spatial_wkt else None,
                spatial_query_passed=(spatial_wkt == "POINT(85.8259 20.2938)"),
                ssl_active=ssl_active,
            )
