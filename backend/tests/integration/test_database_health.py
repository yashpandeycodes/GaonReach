"""Tests for database connectivity checks and health endpoint contract mapping."""

from __future__ import annotations

import asyncio
import copy
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import yaml
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import AsyncEngine

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPTS_DIR = REPO_ROOT / "contracts" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from app.core.config import Settings  # noqa: E402
from app.database.health import DatabaseCheckResult, check_database_connectivity  # noqa: E402
from app.main import create_app  # noqa: E402
from validate_contracts import build_format_checker, load_schema_registry  # noqa: E402


def _make_mock_engine(*, scalar_value: int | None = 1, side_effect: Exception | None = None) -> MagicMock:
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = scalar_value

    mock_conn = AsyncMock()
    if side_effect is not None:
        mock_conn.execute.side_effect = side_effect
    else:
        mock_conn.execute.return_value = mock_result

    mock_cm = MagicMock()
    if side_effect is not None and isinstance(side_effect, TimeoutError):
        mock_cm.__aenter__ = AsyncMock(side_effect=side_effect)
    else:
        mock_cm.__aenter__ = AsyncMock(return_value=mock_conn)
    mock_cm.__aexit__ = AsyncMock(return_value=False)

    mock_engine = MagicMock(spec=AsyncEngine)
    mock_engine.connect.return_value = mock_cm
    return mock_engine


def test_check_database_connectivity_states_and_sanitization() -> None:
    async def _run() -> None:
        unconf = await check_database_connectivity(None)
        assert unconf == DatabaseCheckResult(status="unconfigured", category="unconfigured")

        ok_engine = _make_mock_engine(scalar_value=1)
        ok_res = await check_database_connectivity(ok_engine)
        assert ok_res == DatabaseCheckResult(status="connected", category="connected")

        timeout_engine = _make_mock_engine(side_effect=asyncio.TimeoutError("timed out"))
        to_res = await check_database_connectivity(timeout_engine)
        assert to_res == DatabaseCheckResult(status="unavailable", category="timeout")

        ssl_exc = OperationalError(
            "SELECT 1",
            {},
            Exception("SSL certificate verify failed for postgresql://user:secret@host/db"),
        )
        ssl_engine = _make_mock_engine(side_effect=ssl_exc)
        ssl_res = await check_database_connectivity(ssl_engine)
        assert ssl_res == DatabaseCheckResult(status="unavailable", category="ssl_error")

        down_exc = OperationalError("SELECT 1", {}, Exception("connection refused"))
        down_engine = _make_mock_engine(side_effect=down_exc)
        down_res = await check_database_connectivity(down_engine)
        assert down_res == DatabaseCheckResult(status="unavailable", category="unavailable")

    asyncio.run(_run())


def test_health_connected_response_matches_phase0b_openapi_schema() -> None:
    settings = Settings(
        _env_file=None,
        app_env="test",
        database_url="postgresql+psycopg://u:secretpwd@127.0.0.1:59999/db?sslmode=verify-full",
    )
    app = create_app(settings=settings)

    with patch.object(AsyncEngine, "dispose", new=AsyncMock()):
        with patch(
            "app.api.v1.endpoints.health.check_database_connectivity",
            new=AsyncMock(
                return_value=DatabaseCheckResult(status="connected", category="connected")
            ),
        ):
            with TestClient(app) as c:
                resp = c.get("/api/v1/health")

    assert resp.status_code == 200
    body = resp.json()
    assert body["data"]["status"] == "ok"
    assert body["data"]["database_status"] == "connected"
    assert "secretpwd" not in resp.text

    openapi_raw = yaml.safe_load(
        (REPO_ROOT / "contracts" / "openapi.yaml").read_text(encoding="utf-8")
    )
    comp_schemas = openapi_raw["components"]["schemas"]
    health_response_schema = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "components": {"schemas": copy.deepcopy(comp_schemas)},
        **copy.deepcopy(comp_schemas["HealthResponse"]),
    }
    _, registry = load_schema_registry()
    Draft202012Validator(
        health_response_schema,
        registry=registry,
        format_checker=build_format_checker(),
    ).validate(body)
