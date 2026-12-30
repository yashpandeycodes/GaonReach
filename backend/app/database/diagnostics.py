r"""Read-only CLI diagnostic verifying PostgreSQL, SSL, and PostGIS connectivity.

Run from backend/ directory:
    ..\.venv\Scripts\python.exe -m app.database.diagnostics

Or from repository root:
    .\backend\.venv\Scripts\python.exe -m app.database.diagnostics  (with PYTHONPATH=backend)

Never prints DATABASE_URL, hostnames, usernames, or passwords.
"""

from __future__ import annotations

import asyncio
import sys

from app.core.config import load_settings
from app.database.engine import create_db_engine
from app.database.health import check_database_connectivity, check_postgis_status


async def run_diagnostics() -> int:
    """Execute sanitized read-only PostgreSQL and PostGIS checks."""
    settings = load_settings()
    if settings.database_url is None:
        print("Database configured: NO")
        print("PostgreSQL connection: SKIPPED")
        print("SELECT 1: SKIPPED")
        print("PostGIS available: UNKNOWN")
        return 1

    print("Database configured: YES")
    engine = create_db_engine(settings)
    if engine is None:
        print("PostgreSQL connection: FAILED (engine_uninitialized)")
        return 1

    try:
        db_res = await check_database_connectivity(
            engine, timeout_seconds=max(float(settings.db_health_timeout), 10.0)
        )
        if db_res.status != "connected":
            print(f"PostgreSQL connection: FAILED ({db_res.category})")
            print("SELECT 1: FAIL")
            print("PostGIS available: UNKNOWN")
            return 1

        print("PostgreSQL connection: SUCCESS")
        print("SELECT 1: PASS")

        pgis_res = await check_postgis_status(engine, timeout_seconds=10.0)
        ssl_label = (
            "YES"
            if pgis_res.ssl_active is True
            else ("NO" if pgis_res.ssl_active is False else "UNKNOWN")
        )
        print(f"SSL active: {ssl_label}")
        print(f"PostGIS available: {'YES' if pgis_res.postgis_installed else 'NO'}")
        print(f"PostGIS schema: {pgis_res.extension_schema or 'UNKNOWN'}")
        print(f"PostGIS extension version: {pgis_res.extension_version or 'UNKNOWN'}")
        print(f"Spatial query: {'PASS' if pgis_res.spatial_query_passed else 'FAIL'}")
        if pgis_res.spatial_query_output:
            print(f"Spatial query output: {pgis_res.spatial_query_output}")

        return 0 if (pgis_res.postgis_installed and pgis_res.spatial_query_passed) else 1
    finally:
        await engine.dispose()


def main() -> int:
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    return asyncio.run(run_diagnostics())


if __name__ == "__main__":
    raise SystemExit(main())
