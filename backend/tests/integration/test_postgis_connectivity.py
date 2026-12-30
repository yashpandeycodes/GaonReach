"""Offline PostGIS verification tests plus explicitly opt-in live DB connectivity test."""

from __future__ import annotations

import asyncio
import os
import sys
from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from app.core.config import load_settings
from app.database.engine import create_db_engine
from app.database.health import check_database_connectivity, check_postgis_status


def test_check_postgis_status_parses_extension_and_spatial_point() -> None:
    async def _run() -> None:
        ext_result = MagicMock()
        ext_result.mappings.return_value.first.return_value = {
            "extname": "postgis",
            "extversion": "3.3.7",
            "schema_name": "extensions",
        }
        ver_result = MagicMock()
        ver_result.scalar_one_or_none.return_value = "3.3 USE_GEOS=1 USE_PROJ=1"
        spatial_result = MagicMock()
        spatial_result.scalar_one_or_none.return_value = "POINT(85.8259 20.2938)"
        ssl_result = MagicMock()
        ssl_result.scalar_one_or_none.return_value = True

        mock_conn = AsyncMock()
        mock_conn.execute.side_effect = [
            ext_result,
            ver_result,
            spatial_result,
            ssl_result,
        ]
        mock_cm = MagicMock()
        mock_cm.__aenter__ = AsyncMock(return_value=mock_conn)
        mock_cm.__aexit__ = AsyncMock(return_value=False)

        mock_engine = MagicMock(spec=AsyncEngine)
        mock_engine.connect.return_value = mock_cm

        res = await check_postgis_status(mock_engine)
        assert res.postgis_installed is True
        assert res.extension_name == "postgis"
        assert res.extension_version == "3.3.7"
        assert res.extension_schema == "extensions"
        assert res.spatial_query_output == "POINT(85.8259 20.2938)"
        assert res.spatial_query_passed is True
        assert res.ssl_active is True

    asyncio.run(_run())


@pytest.mark.skipif(
    os.getenv("GAONREACH_RUN_LIVE_DB_TESTS") != "1",
    reason="Opt-in live Supabase DB check disabled by default (set GAONREACH_RUN_LIVE_DB_TESTS=1).",
)
def test_live_supabase_postgresql_and_postgis_read_only() -> None:
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

    async def _run() -> None:
        settings = load_settings()
        assert settings.database_url is not None
        engine = create_db_engine(settings)
        assert engine is not None
        try:
            db_res = await check_database_connectivity(engine, timeout_seconds=10.0)
            assert db_res.status == "connected"
            pgis = await check_postgis_status(engine, timeout_seconds=10.0)
            assert pgis.postgis_installed is True
            assert pgis.extension_schema == "extensions"
            assert pgis.spatial_query_passed is True
        finally:
            await engine.dispose()

    asyncio.run(_run())
