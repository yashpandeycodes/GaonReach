"""Opt-in read-only live Supabase PostgreSQL/PostGIS integrity tests (Phase 2F).

Safety & Execution Rules:
- Disabled by default unless GAONREACH_RUN_LIVE_DB_TESTS=1 is explicitly set.
- Skipped test runs never read backend/.env or instantiate database engines.
- Live runs use DATABASE_URL strictly (never MIGRATION_DATABASE_URL), enforce
  verified Supabase targets + sslmode=verify-full + active TLS, execute inside
  server-enforced READ ONLY PostgreSQL transactions (`SET TRANSACTION READ ONLY`)
  that always roll back cleanly, and issue SELECT/SET inspection queries only.
- Note: Passing queries execute as the configured runtime connection role (owner in
  Phase 2), which bypasses RLS in PostgreSQL. Therefore these checks verify RLS
  enablement and zero unintended direct grants to anon/authenticated/service_role,
  NOT least-privilege application-user RLS enforcement (which requires a dedicated
  non-owner runtime role in Phase 3+).
"""

from __future__ import annotations

import asyncio
import os
import re
import sys
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from app.core.config import Settings, load_settings
from app.database.engine import create_db_engine
from database.seed.mapping import deterministic_entity_uuid
from database.seed.persistence import _normalize_sync_url, _validate_target_database_url
from database.seed.validation import ENDPOINT_NODE_TOLERANCE_M, EXPECTED_COUNTS, EXPECTED_ID_SETS

LIVE_DB_ENV_VAR = "GAONREACH_RUN_LIVE_DB_TESTS"
LIVE_DB_ENABLED = os.getenv(LIVE_DB_ENV_VAR) == "1"

# Maintainable Phase 2 schema baseline expectations.
# Future Alembic revisions should update this mapping intentionally alongside new tests.
EXPECTED_MIGRATION_REVISION = "20261230_0001"
PHASE_2_SCHEMA_EXPECTATIONS: dict[str, Any] = {
    "application_tables": (
        "villages",
        "profiles",
        "road_nodes",
        "road_segments",
        "facilities",
        "landmarks",
        "residential_access_points",
        "road_observations",
        "reports",
        "report_media",
        "ai_analyses",
        "verifications",
        "route_history",
        "simulation_history",
    ),
    "primary_keys": 14,
    "foreign_keys": 34,
    "composite_foreign_keys": 15,
    "unique_constraints": 13,
    "check_constraints": 55,
    "explicit_indexes_total": 32,
    "explicit_gist_indexes": 7,
    "explicit_btree_indexes": 25,
    "spatial_columns": {
        ("villages", "center_geom"): (4326, "POINT"),
        ("road_nodes", "geom"): (4326, "POINT"),
        ("road_segments", "geom"): (4326, "LINESTRING"),
        ("facilities", "geom"): (4326, "POINT"),
        ("landmarks", "geom"): (4326, "POINT"),
        ("residential_access_points", "geom"): (4326, "POINT"),
        ("reports", "gps_geom"): (4326, "POINT"),
    },
    "rls_locked_tables": 15,  # 14 application tables + public.alembic_version
    "expected_policies": 0,
}

EXPECTED_GEODESIC_LENGTH_TOLERANCE_M = 1.0
BASELINE_REF_TIMESTAMP_UTC = datetime(2026, 12, 30, 4, 30, tzinfo=timezone.utc)
OBS_008_TIMESTAMP_UTC = datetime(2026, 11, 15, 4, 30, tzinfo=timezone.utc)
OBS_009_TIMESTAMP_UTC = datetime(2026, 11, 10, 4, 0, tzinfo=timezone.utc)

LIVE_CONNECT_TIMEOUT_SECONDS = 25.0
LIVE_STATEMENT_TIMEOUT_MS = 30000
LIVE_TEST_TOTAL_TIMEOUT_SECONDS = 90.0

_ALLOWED_SET_STATEMENTS: frozenset[str] = frozenset(
    {
        "SET TRANSACTION READ ONLY",
        "SET LOCAL SEARCH_PATH TO PUBLIC, EXTENSIONS",
        f"SET LOCAL STATEMENT_TIMEOUT = '{LIVE_STATEMENT_TIMEOUT_MS}'",
    }
)

_FORBIDDEN_SQL_PATTERN = re.compile(
    r"\b(INSERT|UPDATE|DELETE|TRUNCATE|DROP|ALTER|CREATE|GRANT|REVOKE|MERGE|COPY|"
    r"LOCK|CALL|DO|VACUUM|REINDEX|CLUSTER|COMMENT|SECURITY|EXECUTE|INTO|"
    r"READ\s+WRITE|FOR\s+UPDATE|FOR\s+SHARE)\b",
    re.IGNORECASE,
)


def _assert_read_only_sql(sql: str) -> None:
    """Defense-in-depth guard allowing only single SELECT queries and fixed read-only SETs.

    PostgreSQL server-level `SET TRANSACTION READ ONLY` remains the primary enforcement
    mechanism inside `_open_verified_read_only_connection`.
    """
    stripped = sql.strip()
    if not stripped:
        raise AssertionError("Refusing empty SQL statement inside live read-only test.")
    if "--" in stripped or "/*" in stripped or "*/" in stripped:
        raise AssertionError("Refusing SQL comments inside live read-only test.")
    if ";" in stripped:
        raise AssertionError("Refusing semicolons or multi-statement SQL inside live read-only test.")

    normalized_set = " ".join(stripped.split()).upper()
    if normalized_set in _ALLOWED_SET_STATEMENTS:
        return

    if re.match(r"^SET(?:\s|$)", stripped, re.IGNORECASE):
        raise AssertionError(
            "Refusing unauthorized SET SQL statement inside live read-only test."
        )

    if not re.match(r"^SELECT(?:\s+|$)", stripped, re.IGNORECASE):
        raise AssertionError("Refusing non-SELECT SQL statement inside live read-only test.")

    if _FORBIDDEN_SQL_PATTERN.search(stripped):
        raise AssertionError("Refusing mutating/DDL SQL keyword inside live read-only test.")


@asynccontextmanager
async def _ro_timeout_stage(
    *,
    stage: str,
    query_purpose: str,
    pending_operation: str,
    timeout_seconds: float,
) -> AsyncIterator[None]:
    """Enforce bounded stage timeout with sanitized diagnostic context and preserved chain."""
    started = time.monotonic()
    try:
        async with asyncio.timeout(timeout_seconds):
            yield
    except TimeoutError as exc:
        elapsed = round(time.monotonic() - started, 3)
        raise TimeoutError(
            f"Live DB timeout during stage={stage!r} "
            f"(purpose={query_purpose!r}, pending={pending_operation!r}, "
            f"elapsed={elapsed}s, threshold={timeout_seconds}s)."
        ) from exc


async def _ro_execute(
    conn: AsyncConnection,
    sql: str,
    params: dict[str, Any] | None = None,
    *,
    stage: str = "test_execution",
    purpose: str = "read_only_query",
):
    _assert_read_only_sql(sql)
    started = time.monotonic()
    try:
        return await conn.execute(text(sql), params or {})
    except TimeoutError as exc:
        elapsed = round(time.monotonic() - started, 3)
        raise TimeoutError(
            f"Live DB timeout during stage={stage!r} "
            f"(purpose={purpose!r}, pending='sql_execution', "
            f"elapsed={elapsed}s, threshold={LIVE_TEST_TOTAL_TIMEOUT_SECONDS}s)."
        ) from exc
    except SQLAlchemyError as exc:
        # PostgreSQL SQLSTATE 57014 = query_canceled (e.g. statement_timeout); never expose params
        orig = getattr(exc, "orig", None)
        sqlstate = getattr(orig, "sqlstate", None) or getattr(orig, "pgcode", None)
        if sqlstate == "57014":
            elapsed = round(time.monotonic() - started, 3)
            raise TimeoutError(
                f"PostgreSQL statement timeout during stage={stage!r} "
                f"(purpose={purpose!r}, pending='sql_execution', "
                f"elapsed={elapsed}s, threshold={LIVE_STATEMENT_TIMEOUT_MS / 1000.0}s)."
            ) from None
        raise


def _validate_live_test_settings(settings: Settings) -> None:
    """Ensure DATABASE_URL only (never MIGRATION_DATABASE_URL) targets Supabase over verify-full."""
    if settings.database_url is None:
        raise AssertionError(
            "DATABASE_URL must be configured for opt-in live DB verification "
            "(falling back to MIGRATION_DATABASE_URL is strictly disabled)."
        )
    sync_url = _normalize_sync_url(settings.database_url.get_secret_value())
    _validate_target_database_url(sync_url, settings)


@dataclass(frozen=True, slots=True)
class TLSStatus:
    """Verified client-side TLS state plus optional server-hop pg_stat_ssl diagnostic."""

    client_tls_active: bool
    server_hop_ssl: bool | None


async def verify_connection_tls(conn: AsyncConnection) -> TLSStatus:
    """Verify genuine client-side TLS via Psycopg 3 pgconn.ssl_in_use without closing raw conn.

    Supabase's Session Pooler terminates client-side TLS independently, so pg_stat_ssl
    reflects only the pooler-to-PostgreSQL hop and cannot verify client-to-pooler encryption.
    pg_stat_ssl is retained solely as an honest optional server-hop diagnostic.
    """
    try:
        raw_connection = await conn.get_raw_connection()
    except Exception as exc:
        raise AssertionError(
            f"Client-side TLS status unavailable: failed to inspect raw driver connection ({type(exc).__name__})."
        ) from None

    driver_connection = getattr(raw_connection, "driver_connection", None)
    pgconn = getattr(driver_connection, "pgconn", None)
    if pgconn is None or not hasattr(pgconn, "ssl_in_use"):
        raise AssertionError(
            "Client-side TLS status unavailable: driver connection does not expose pgconn.ssl_in_use."
        )

    raw_ssl_flag = getattr(pgconn, "ssl_in_use", None)
    if not isinstance(raw_ssl_flag, (bool, int)):
        raise AssertionError(
            "Client-side TLS status unavailable: pgconn.ssl_in_use returned non-boolean state."
        )

    client_tls_active = bool(raw_ssl_flag)
    if not client_tls_active:
        raise AssertionError(
            "Client-side TLS verification failed: active TLS/SSL connection to server/pooler is required."
        )

    server_hop_ssl: bool | None = None
    try:
        hop_val = (
            await _ro_execute(
                conn,
                "SELECT ssl FROM pg_stat_ssl WHERE pid = pg_backend_pid()",
                stage="preflight_tls",
                purpose="inspect_server_hop_ssl",
            )
        ).scalar_one_or_none()
        if isinstance(hop_val, bool):
            server_hop_ssl = hop_val
    except SQLAlchemyError:
        server_hop_ssl = None

    return TLSStatus(
        client_tls_active=client_tls_active,
        server_hop_ssl=server_hop_ssl,
    )


@asynccontextmanager
async def _open_verified_read_only_connection(
    *,
    connect_timeout_seconds: float = LIVE_CONNECT_TIMEOUT_SECONDS,
    overall_timeout_seconds: float = LIVE_TEST_TOTAL_TIMEOUT_SECONDS,
) -> AsyncIterator[AsyncConnection]:
    """Open a verified Supabase AsyncConnection inside a server-enforced READ ONLY transaction."""
    settings = load_settings()
    _validate_live_test_settings(settings)
    engine = create_db_engine(settings)
    assert engine is not None
    try:
        conn_cm = engine.connect()
        async with _ro_timeout_stage(
            stage="connection_establishment",
            query_purpose="open_database_connection",
            pending_operation="connection_establishment",
            timeout_seconds=connect_timeout_seconds,
        ):
            conn = await conn_cm.__aenter__()

        conn_exc_info: tuple[Any, Any, Any] = (None, None, None)
        try:
            async with _ro_timeout_stage(
                stage="test_execution",
                query_purpose="read_only_verification_session",
                pending_operation="sql_execution",
                timeout_seconds=overall_timeout_seconds,
            ):
                trans = await conn.begin()
                try:
                    await _ro_execute(
                        conn,
                        "SET TRANSACTION READ ONLY",
                        stage="preflight_tx",
                        purpose="enforce_read_only_transaction",
                    )
                    await _ro_execute(
                        conn,
                        "SET LOCAL search_path TO public, extensions",
                        stage="preflight_tx",
                        purpose="set_search_path",
                    )
                    await _ro_execute(
                        conn,
                        "SET LOCAL statement_timeout = '30000'",
                        stage="preflight_tx",
                        purpose="set_statement_timeout",
                    )

                    tls_status = await verify_connection_tls(conn)
                    assert tls_status.client_tls_active is True

                    identity = (
                        await _ro_execute(
                            conn,
                            """
                            SELECT
                                current_database() AS current_db,
                                current_schema() AS current_sch,
                                EXISTS (
                                    SELECT 1
                                    FROM pg_class c
                                    JOIN pg_namespace n ON n.oid = c.relnamespace
                                    WHERE n.nspname = 'auth'
                                      AND c.relname = 'users'
                                      AND c.relkind IN ('r', 'p')
                                ) AS auth_users_ok
                            """,
                            stage="preflight_target",
                            purpose="verify_database_schema_and_auth_users",
                        )
                    ).mappings().one()
                    assert identity["current_db"] == "postgres", (
                        f"Unexpected target database {identity['current_db']!r}."
                    )
                    assert identity["current_sch"] == "public", (
                        f"Unexpected default schema {identity['current_sch']!r}."
                    )
                    assert identity["auth_users_ok"] is True, (
                        "Supabase auth.users table not detected."
                    )

                    yield conn
                finally:
                    await trans.rollback()
        except BaseException:
            conn_exc_info = sys.exc_info()
            raise
        finally:
            await conn_cm.__aexit__(*conn_exc_info)
    finally:
        await engine.dispose()


def _run_live(coro_fn) -> None:
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(coro_fn())


def test_offline_live_test_guard_rejects_write_statements_and_migration_fallback() -> None:
    """Offline safety test verifying read-only SQL guard and MIGRATION_DATABASE_URL isolation."""
    # Mutating / DDL / DCL statements must stay rejected
    for bad_sql in (
        "INSERT INTO public.villages VALUES ('x')",
        "UPDATE public.villages SET name = 'x'",
        "DELETE FROM public.villages",
        "TRUNCATE TABLE public.villages",
        "DROP TABLE public.villages",
        "ALTER TABLE public.villages ADD COLUMN x int",
        "CREATE TABLE public.tmp (id int)",
        "GRANT SELECT ON public.villages TO anon",
        "REVOKE ALL ON public.villages FROM PUBLIC",
        "SELECT * INTO public.tmp_copy FROM public.villages",
    ):
        with pytest.raises(AssertionError):
            _assert_read_only_sql(bad_sql)

    # Multi-statement attempts must stay rejected
    for multi_sql in (
        "SELECT 1; SELECT 2",
        "SELECT 1; DROP TABLE public.villages;",
        "SELECT 1;",
    ):
        with pytest.raises(AssertionError):
            _assert_read_only_sql(multi_sql)

    # Writable CTEs and parenthesized tricks must stay rejected
    for cte_or_paren_sql in (
        "WITH wiped AS (DELETE FROM public.villages RETURNING id) SELECT * FROM wiped",
        "WITH added AS (INSERT INTO public.villages(id) VALUES ('x') RETURNING id) SELECT * FROM added",
        "WITH edited AS (UPDATE public.villages SET name = 'x' RETURNING id) SELECT * FROM edited",
        "(DELETE FROM public.villages)",
        "(SELECT 1)",
    ):
        with pytest.raises(AssertionError):
            _assert_read_only_sql(cte_or_paren_sql)

    # Attempts to disable read-only mode or execute arbitrary SET must stay rejected
    for bad_set_sql in (
        "SET TRANSACTION READ WRITE",
        "SET SESSION CHARACTERISTICS AS TRANSACTION READ WRITE",
        "SET default_transaction_read_only = off",
        "SET LOCAL statement_timeout = '0'",
        "SET ROLE postgres",
    ):
        with pytest.raises(AssertionError):
            _assert_read_only_sql(bad_set_sql)

    # Permitted single-line, multiline, leading-whitespace SELECTs & allowed SETs pass
    for allowed_sql in (
        "SELECT 1",
        "   \t\n  SELECT 1  \n ",
        "\n                    SELECT\n                        c.contype AS contype\n                    FROM pg_constraint c\n                    ",
        "\n                        SELECT\n                            node_code AS code,\n                            (extensions.ST_SRID(geom) = 4326) AS srid_ok\n                        FROM public.road_nodes\n                        ",
        "\n                    SELECT\n                        r.segment_code AS code,\n                        extensions.ST_Distance(\n                            CAST(extensions.ST_StartPoint(r.geom) AS extensions.geography),\n                            CAST(sn.geom AS extensions.geography)\n                        ) AS start_offset_m\n                    FROM public.road_segments r\n                    JOIN public.road_nodes sn ON sn.id = r.start_node_id\n                    ",
        "SET TRANSACTION READ ONLY",
        "  SET   LOCAL   search_path   TO   public,   extensions  ",
        f"SET LOCAL statement_timeout = '{LIVE_STATEMENT_TIMEOUT_MS}'",
    ):
        _assert_read_only_sql(allowed_sql)

    with pytest.raises(AssertionError, match="unauthorized SET"):
        _assert_read_only_sql("SET LOCAL statement_timeout = '10000'")

    settings_mig_only = Settings(
        _env_file=None,
        DATABASE_URL=None,
        MIGRATION_DATABASE_URL="postgresql+psycopg://postgres:secret@db.myref.supabase.co:5432/postgres?sslmode=verify-full",
    )
    with pytest.raises(AssertionError, match="MIGRATION_DATABASE_URL"):
        _validate_live_test_settings(settings_mig_only)


def test_offline_all_live_ro_execute_queries_pass_read_only_guard() -> None:
    """Verify every SQL statement sent to _ro_execute in this module passes _assert_read_only_sql."""
    import ast
    from pathlib import Path

    src = Path(__file__).read_text(encoding="utf-8")
    tree = ast.parse(src)
    calls = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "_ro_execute"
    ]
    assert len(calls) >= 20
    for call in calls:
        arg = call.args[1]
        if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
            sql_sample = arg.value
        elif isinstance(arg, ast.JoinedStr):
            sql_sample = "".join(
                part.value if isinstance(part, ast.Constant) else "placeholder_col"
                for part in arg.values
            )
        else:
            raise AssertionError(f"Unsupported SQL AST node in _ro_execute at line {call.lineno}")
        _assert_read_only_sql(sql_sample)


def _make_mock_async_conn(
    *,
    client_ssl: Any = True,
    has_pgconn: bool = True,
    has_driver_conn: bool = True,
    raw_conn_error: Exception | None = None,
    server_hop_ssl: Any = False,
) -> tuple[AsyncConnection, MagicMock, MagicMock]:
    """Build an AsyncConnection mock exercising get_raw_connection().driver_connection.pgconn."""
    driver_conn = MagicMock()
    driver_conn.close = MagicMock()
    if has_pgconn:
        pgconn = MagicMock()
        if client_ssl is _MISSING_ATTR:
            del pgconn.ssl_in_use
        else:
            pgconn.ssl_in_use = client_ssl
        driver_conn.pgconn = pgconn
    else:
        driver_conn.pgconn = None

    raw_conn = MagicMock()
    raw_conn.close = MagicMock()
    raw_conn.driver_connection = driver_conn if has_driver_conn else None

    conn = MagicMock(spec=AsyncConnection)
    if raw_conn_error is not None:
        conn.get_raw_connection = AsyncMock(side_effect=raw_conn_error)
    else:
        conn.get_raw_connection = AsyncMock(return_value=raw_conn)

    stat_res = MagicMock()
    stat_res.scalar_one_or_none.return_value = server_hop_ssl
    conn.execute = AsyncMock(return_value=stat_res)
    return conn, raw_conn, driver_conn


_MISSING_ATTR = object()


def test_offline_tls_check_passes_when_client_tls_active_and_pg_stat_ssl_false(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Supabase Session Pooler case: client TLS active while pooler-to-DB hop reports False."""
    conn, raw_conn, driver_conn = _make_mock_async_conn(client_ssl=True, server_hop_ssl=False)
    status = asyncio.run(verify_connection_tls(conn))
    assert status.client_tls_active is True
    assert status.server_hop_ssl is False
    raw_conn.close.assert_not_called()
    driver_conn.close.assert_not_called()

    # Exercise full _open_verified_read_only_connection flow with Session Pooler behavior
    tx = MagicMock()
    tx.rollback = AsyncMock()
    full_conn, full_raw, full_driver = _make_mock_async_conn(client_ssl=True, server_hop_ssl=False)
    full_conn.begin = AsyncMock(return_value=tx)

    def _exec_side_effect(stmt, *_a, **_k):
        sql_s = str(stmt)
        res = MagicMock()
        if "pg_stat_ssl" in sql_s:
            res.scalar_one_or_none.return_value = False
        elif "current_database()" in sql_s and "current_schema()" in sql_s:
            res.mappings.return_value.one.return_value = {
                "current_db": "postgres",
                "current_sch": "public",
                "auth_users_ok": True,
            }
        else:
            res.scalar_one_or_none.return_value = None
        return res

    full_conn.execute = AsyncMock(side_effect=_exec_side_effect)
    conn_cm = MagicMock()
    conn_cm.__aenter__ = AsyncMock(return_value=full_conn)
    conn_cm.__aexit__ = AsyncMock(return_value=False)
    mock_engine = MagicMock(spec=AsyncEngine)
    mock_engine.connect.return_value = conn_cm
    mock_engine.dispose = AsyncMock()

    secret_pw = "secret_pw_not_leaked"
    pooler_settings = Settings(
        _env_file=None,
        SUPABASE_URL="https://expectedref.supabase.co",
        DATABASE_URL=f"postgresql+psycopg://postgres.expectedref:{secret_pw}@aws-0-ap-south-1.pooler.supabase.com:5432/postgres?sslmode=verify-full",
    )
    current_module = sys.modules[__name__]
    monkeypatch.setattr(current_module, "load_settings", lambda: pooler_settings)
    monkeypatch.setattr(current_module, "create_db_engine", lambda _s: mock_engine)

    async def _exercise() -> None:
        async with _open_verified_read_only_connection() as verified_conn:
            assert verified_conn is full_conn

    asyncio.run(_exercise())
    tx.rollback.assert_awaited_once()
    mock_engine.dispose.assert_awaited_once()
    full_raw.close.assert_not_called()
    full_driver.close.assert_not_called()


def test_offline_tls_check_fails_when_client_tls_inactive() -> None:
    """Reject inactive client-side TLS even if server pg_stat_ssl reports True."""
    conn, raw_conn, driver_conn = _make_mock_async_conn(client_ssl=False, server_hop_ssl=True)
    with pytest.raises(AssertionError, match="Client-side TLS verification failed"):
        asyncio.run(verify_connection_tls(conn))
    raw_conn.close.assert_not_called()
    driver_conn.close.assert_not_called()


def test_offline_tls_check_fails_safely_when_client_tls_unavailable() -> None:
    """Fail safely without falling back to pg_stat_ssl when client TLS state is unavailable."""
    unavailable_cases = (
        _make_mock_async_conn(has_driver_conn=False, server_hop_ssl=True),
        _make_mock_async_conn(has_pgconn=False, server_hop_ssl=True),
        _make_mock_async_conn(client_ssl=_MISSING_ATTR, server_hop_ssl=True),
        _make_mock_async_conn(client_ssl=None, server_hop_ssl=True),
        _make_mock_async_conn(raw_conn_error=RuntimeError("raw handle unavailable"), server_hop_ssl=True),
    )
    for conn, raw_conn, driver_conn in unavailable_cases:
        with pytest.raises(AssertionError, match="Client-side TLS status unavailable"):
            asyncio.run(verify_connection_tls(conn))
        raw_conn.close.assert_not_called()
        driver_conn.close.assert_not_called()


def test_offline_tls_check_passes_when_client_tls_active_and_pg_stat_ssl_true() -> None:
    """Direct encrypted PostgreSQL case: both client TLS and server-hop pg_stat_ssl are True."""
    conn, raw_conn, driver_conn = _make_mock_async_conn(client_ssl=True, server_hop_ssl=True)
    status = asyncio.run(verify_connection_tls(conn))
    assert status.client_tls_active is True
    assert status.server_hop_ssl is True
    raw_conn.close.assert_not_called()
    driver_conn.close.assert_not_called()


def test_offline_timeout_diagnostics_separate_connect_and_query_stages(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify separate connect vs statement vs overall timeouts with sanitized diagnostics."""
    from sqlalchemy.exc import OperationalError

    secret_pw = "very_secret_db_pw_42"
    pooler_settings = Settings(
        _env_file=None,
        SUPABASE_URL="https://expectedref.supabase.co",
        DATABASE_URL=(
            f"postgresql+psycopg://postgres.expectedref:{secret_pw}"
            "@aws-0-ap-south-1.pooler.supabase.com:5432/postgres?sslmode=verify-full"
        ),
    )
    current_module = sys.modules[__name__]
    monkeypatch.setattr(current_module, "load_settings", lambda: pooler_settings)

    # 1. Connection-establishment timeout diagnostic + engine disposal
    slow_conn_cm = MagicMock()

    async def _slow_enter(*_args, **_kwargs):
        await asyncio.sleep(0.2)
        return MagicMock()

    slow_conn_cm.__aenter__ = AsyncMock(side_effect=_slow_enter)
    slow_conn_cm.__aexit__ = AsyncMock(return_value=False)
    slow_engine = MagicMock(spec=AsyncEngine)
    slow_engine.connect.return_value = slow_conn_cm
    slow_engine.dispose = AsyncMock()
    monkeypatch.setattr(current_module, "create_db_engine", lambda _s: slow_engine)

    async def _trigger_connect_timeout() -> None:
        async with _open_verified_read_only_connection(connect_timeout_seconds=0.01):
            pass

    with pytest.raises(TimeoutError) as exc_conn:
        asyncio.run(_trigger_connect_timeout())
    msg_conn = str(exc_conn.value)
    assert "stage='connection_establishment'" in msg_conn
    assert "pending='connection_establishment'" in msg_conn
    assert "threshold=0.01s" in msg_conn
    assert "elapsed=" in msg_conn
    assert secret_pw not in msg_conn
    assert isinstance(exc_conn.value.__cause__, TimeoutError)
    slow_engine.dispose.assert_awaited_once()

    # 2. Overall test-execution timeout diagnostic + rollback + engine disposal
    tx = MagicMock()
    tx.rollback = AsyncMock()
    ok_conn, _, _ = _make_mock_async_conn(client_ssl=True, server_hop_ssl=False)
    ok_conn.begin = AsyncMock(return_value=tx)

    async def _slow_exec(stmt, *_a, **_k):
        sql_s = str(stmt)
        if "SELECT 1 FROM pg_sleep_sim" in sql_s or "current_database()" in sql_s:
            await asyncio.sleep(0.2)
        res = MagicMock()
        res.scalar_one_or_none.return_value = False
        return res

    ok_conn.execute = AsyncMock(side_effect=_slow_exec)
    ok_cm = MagicMock()
    ok_cm.__aenter__ = AsyncMock(return_value=ok_conn)
    ok_cm.__aexit__ = AsyncMock(return_value=False)
    ok_engine = MagicMock(spec=AsyncEngine)
    ok_engine.connect.return_value = ok_cm
    ok_engine.dispose = AsyncMock()
    monkeypatch.setattr(current_module, "create_db_engine", lambda _s: ok_engine)

    async def _trigger_exec_timeout() -> None:
        async with _open_verified_read_only_connection(
            connect_timeout_seconds=5.0,
            overall_timeout_seconds=0.02,
        ):
            pass

    with pytest.raises(TimeoutError) as exc_exec:
        asyncio.run(_trigger_exec_timeout())
    msg_exec = str(exc_exec.value)
    assert "stage='test_execution'" in msg_exec
    assert "pending='sql_execution'" in msg_exec
    assert "threshold=0.02s" in msg_exec
    assert secret_pw not in msg_exec
    assert isinstance(exc_exec.value.__cause__, TimeoutError)
    tx.rollback.assert_awaited_once()
    ok_engine.dispose.assert_awaited_once()

    # 3. PostgreSQL statement_timeout (SQLSTATE 57014) sanitized without leaking params
    sensitive_param = "SENSITIVE_RESIDENTIAL_MARKER_XYZ"
    pg_orig = type("_PgCanceled", (Exception,), {"sqlstate": "57014"})(
        f"canceling statement due to statement timeout near {sensitive_param}"
    )
    sa_timeout_exc = OperationalError(
        "SELECT 1", {"hidden_param": sensitive_param}, pg_orig
    )
    stmt_conn = MagicMock(spec=AsyncConnection)
    stmt_conn.execute = AsyncMock(side_effect=sa_timeout_exc)

    with pytest.raises(TimeoutError) as exc_stmt:
        asyncio.run(
            _ro_execute(
                stmt_conn,
                "SELECT 1",
                {"hidden_param": sensitive_param},
                stage="schema_verification",
                purpose="inspect_postgis_spatial_columns",
            )
        )
    msg_stmt = str(exc_stmt.value)
    assert "PostgreSQL statement timeout" in msg_stmt
    assert "stage='schema_verification'" in msg_stmt
    assert "purpose='inspect_postgis_spatial_columns'" in msg_stmt
    assert "threshold=30.0s" in msg_stmt
    assert sensitive_param not in msg_stmt


def test_offline_consolidated_schema_and_rls_queries_minimize_round_trips(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify consolidated schema (5 queries) and RLS (4 queries vs 184) preserve all assertions."""
    current_module = sys.modules[__name__]
    seen_queries: list[str] = []

    class _FakeConn:
        async def execute(self, stmt, params=None):
            sql_s = str(stmt)
            _assert_read_only_sql(sql_s)
            seen_queries.append(sql_s)
            res = MagicMock()

            if "alembic_revisions" in sql_s:
                res.mappings.return_value.one.return_value = {
                    "alembic_revisions": [EXPECTED_MIGRATION_REVISION],
                    "public_tables": list(PHASE_2_SCHEMA_EXPECTATIONS["application_tables"])
                    + ["alembic_version"],
                }
            elif "FROM pg_constraint c" in sql_s and "GROUP BY c.contype" in sql_s:
                res.mappings.return_value.all.return_value = [
                    {"contype": "p", "cnt": 14, "composite_cnt": 0, "unvalidated_cnt": 0},
                    {"contype": "f", "cnt": 34, "composite_cnt": 15, "unvalidated_cnt": 0},
                    {"contype": "u", "cnt": 13, "composite_cnt": 0, "unvalidated_cnt": 0},
                    {"contype": "c", "cnt": 55, "composite_cnt": 0, "unvalidated_cnt": 0},
                ]
            elif "FROM pg_index i" in sql_s:
                res.mappings.return_value.all.return_value = [
                    {"access_method": "gist", "cnt": 7, "invalid_cnt": 0},
                    {"access_method": "btree", "cnt": 25, "invalid_cnt": 0},
                ]
            elif "postgis_typmod_srid" in sql_s:
                res.mappings.return_value.all.return_value = [
                    {"f_table_name": tbl, "f_geometry_column": col, "srid": srid, "type": gtype}
                    for (tbl, col), (srid, gtype) in PHASE_2_SCHEMA_EXPECTATIONS[
                        "spatial_columns"
                    ].items()
                ]
            elif "fk_profiles_id_auth_users" in sql_s:
                res.mappings.return_value.one_or_none.return_value = {
                    "conname": "fk_profiles_id_auth_users",
                    "confdeltype": "r",
                    "convalidated": True,
                    "src_col": "id",
                    "ref_schema": "auth",
                    "ref_table": "users",
                    "ref_col": "id",
                }
            elif "policy_count" in sql_s:
                all_15 = list(PHASE_2_SCHEMA_EXPECTATIONS["application_tables"]) + [
                    "alembic_version"
                ]
                res.mappings.return_value.all.return_value = [
                    {"table_name": tbl, "rls_enabled": True, "policy_count": 0} for tbl in all_15
                ]
            elif "has_table_privilege" in sql_s:
                res.mappings.return_value.all.return_value = []
            elif "aclexplode" in sql_s:
                res.mappings.return_value.all.return_value = []
            else:
                raise AssertionError(f"Unexpected SQL query in mock: {sql_s[:80]}")
            return res

    @asynccontextmanager
    async def _fake_open(**_kwargs):
        yield _FakeConn()

    monkeypatch.setattr(current_module, "_open_verified_read_only_connection", _fake_open)

    seen_queries.clear()
    test_live_schema_migration_constraints_and_indexes()
    assert len(seen_queries) == 5

    seen_queries.clear()
    test_live_rls_and_role_privileges_read_only()
    assert len(seen_queries) == 4

    # Verify non-empty privilege matrix row still fails the RLS test cleanly
    class _LeakedPrivConn(_FakeConn):
        async def execute(self, stmt, params=None):
            if "has_table_privilege" in str(stmt):
                res = MagicMock()
                res.mappings.return_value.all.return_value = [
                    {"role_name": "anon", "table_name": "villages", "priv_name": "SELECT"}
                ]
                return res
            return await super().execute(stmt, params)

    @asynccontextmanager
    async def _fake_open_leaked(**_kwargs):
        yield _LeakedPrivConn()

    monkeypatch.setattr(current_module, "_open_verified_read_only_connection", _fake_open_leaked)
    with pytest.raises(AssertionError, match="Unexpected direct role privileges"):
        test_live_rls_and_role_privileges_read_only()


def test_offline_acl_queries_handle_null_empty_and_populated_arrays_safely(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify ACL query structure and violation assertions across table and column checks.

    Note: Offline mocks validate query construction, SQL guard compliance, and Python
    assertion paths only; actual PostgreSQL 17.12 aclexplode/acldefault/has_any_column_privilege
    execution semantics are verified when running live against Supabase.
    """
    current_module = sys.modules[__name__]
    captured_rls_sql: list[str] = []
    captured_params: list[dict[str, Any]] = []

    class _BaseAclStubConn:
        async def execute(self, stmt, params=None):
            sql_s = str(stmt)
            _assert_read_only_sql(sql_s)
            captured_rls_sql.append(sql_s)
            captured_params.append(params or {})
            res = MagicMock()
            all_15 = list(PHASE_2_SCHEMA_EXPECTATIONS["application_tables"]) + ["alembic_version"]
            if "policy_count" in sql_s:
                res.mappings.return_value.all.return_value = [
                    {"table_name": tbl, "rls_enabled": True, "policy_count": 0} for tbl in all_15
                ]
            else:
                res.mappings.return_value.all.return_value = []
            return res

    @asynccontextmanager
    async def _fake_open(**_kwargs):
        yield _BaseAclStubConn()

    monkeypatch.setattr(current_module, "_open_verified_read_only_connection", _fake_open)
    test_live_rls_and_role_privileges_read_only()

    assert len(captured_rls_sql) == 4
    priv_sql, priv_params = captured_rls_sql[1], captured_params[1]
    tbl_acl_sql = captured_rls_sql[2]
    col_acl_sql = captured_rls_sql[3]

    # Combined table + column privilege matrix uses valid privilege lists
    assert "has_table_privilege(" in priv_sql
    assert "has_any_column_privilege(" in priv_sql
    assert priv_params["table_privs"] == ["SELECT", "INSERT", "UPDATE", "DELETE"]
    assert priv_params["col_privs"] == ["SELECT", "INSERT", "UPDATE", "REFERENCES"]

    # Table ACL SQL: NULL -> acldefault('r', c.relowner); empty array -> NULL::aclitem[] (no 0-D '{}')
    assert "WHEN c.relacl IS NULL THEN acldefault('r', c.relowner)" in tbl_acl_sql
    assert "WHEN cardinality(c.relacl) > 0 THEN c.relacl" in tbl_acl_sql
    assert "ELSE CAST(NULL AS aclitem[])" in tbl_acl_sql
    assert "CAST('{}' AS aclitem[])" not in tbl_acl_sql
    assert "acl.grantee = 0" in tbl_acl_sql

    # Column ACL SQL: NULL or empty -> NULL::aclitem[] (no acldefault, no 0-D '{}' in aclexplode)
    assert "acldefault" not in col_acl_sql
    assert "WHEN a.attacl IS NOT NULL AND cardinality(a.attacl) > 0 THEN a.attacl" in col_acl_sql
    assert "ELSE CAST(NULL AS aclitem[])" in col_acl_sql
    assert "CAST('{}' AS aclitem[])" not in col_acl_sql
    assert "acl.grantee = 0" in col_acl_sql

    # Verify PUBLIC table grant, column-any privilege, and populated column ACL all abort
    violation_cases = [
        (
            "inspect_table_acl_grants",
            "FROM pg_class c",
            "a.attacl" not in tbl_acl_sql,
            "Unexpected table ACL grants",
            [{"grantee": "PUBLIC", "table_name": "villages", "privilege_type": "SELECT"}],
        ),
        (
            "inspect_effective_role_table_privileges",
            "has_any_column_privilege",
            True,
            "Unexpected direct role privileges",
            [
                {
                    "role_name": "authenticated",
                    "table_name": "reports",
                    "priv_name": "SELECT",
                    "scope": "column_any",
                }
            ],
        ),
        (
            "inspect_column_acl_grants",
            "a.attacl",
            True,
            "Unexpected column ACL grants",
            [
                {
                    "grantee": "PUBLIC",
                    "table_name": "residential_access_points",
                    "column_name": "geom",
                    "privilege_type": "SELECT",
                }
            ],
        ),
    ]
    for _label, marker, _flag, err_pattern, leaked_rows in violation_cases:

        class _LeakConn(_BaseAclStubConn):
            def __init__(self, m: str, rows: list[dict[str, Any]]) -> None:
                self._marker = m
                self._rows = rows

            async def execute(self, stmt, params=None):
                sql_s = str(stmt)
                if self._marker in sql_s and (
                    self._marker != "FROM pg_class c" or "a.attacl" not in sql_s
                ):
                    if self._marker == "FROM pg_class c" and "policy_count" in sql_s:
                        return await super().execute(stmt, params)
                    res = MagicMock()
                    res.mappings.return_value.all.return_value = self._rows
                    return res
                return await super().execute(stmt, params)

        @asynccontextmanager
        async def _fake_open_case(_m=marker, _r=leaked_rows, **_kwargs):
            yield _LeakConn(_m, _r)

        monkeypatch.setattr(current_module, "_open_verified_read_only_connection", _fake_open_case)
        with pytest.raises(AssertionError, match=err_pattern):
            test_live_rls_and_role_privileges_read_only()


@pytest.mark.skipif(
    not LIVE_DB_ENABLED,
    reason=f"Opt-in live Supabase DB check disabled by default (set {LIVE_DB_ENV_VAR}=1).",
)
def test_live_schema_migration_constraints_and_indexes() -> None:
    """Verify Alembic revision, 14 app tables, keys, constraints, indexes, spatial cols, and Auth FK."""

    async def _run() -> None:
        app_tables = list(PHASE_2_SCHEMA_EXPECTATIONS["application_tables"])
        async with _open_verified_read_only_connection() as conn:
            schema_snapshot = (
                await _ro_execute(
                    conn,
                    """
                    SELECT
                        ARRAY(
                            SELECT version_num
                            FROM public.alembic_version
                        ) AS alembic_revisions,
                        ARRAY(
                            SELECT c.relname
                            FROM pg_class c
                            JOIN pg_namespace n ON n.oid = c.relnamespace
                            WHERE n.nspname = 'public'
                              AND c.relkind IN ('r', 'p')
                        ) AS public_tables
                    """,
                    stage="schema_verification",
                    purpose="inspect_alembic_revision_and_public_tables",
                )
            ).mappings().one()
            assert list(schema_snapshot["alembic_revisions"]) == [EXPECTED_MIGRATION_REVISION]
            public_tables = set(schema_snapshot["public_tables"])
            assert set(app_tables).issubset(public_tables)
            assert "alembic_version" in public_tables

            constraint_rows = (
                await _ro_execute(
                    conn,
                    """
                    SELECT
                        c.contype AS contype,
                        COUNT(*)::int AS cnt,
                        COUNT(*) FILTER (
                            WHERE c.contype = 'f' AND array_length(c.conkey, 1) > 1
                        )::int AS composite_cnt,
                        COUNT(*) FILTER (WHERE NOT c.convalidated)::int AS unvalidated_cnt
                    FROM pg_constraint c
                    JOIN pg_class tbl ON tbl.oid = c.conrelid
                    JOIN pg_namespace ns ON ns.oid = tbl.relnamespace
                    WHERE ns.nspname = 'public'
                      AND tbl.relname = ANY(:app_tables)
                      AND c.contype IN ('p', 'f', 'u', 'c')
                    GROUP BY c.contype
                    """,
                    {"app_tables": app_tables},
                    stage="schema_verification",
                    purpose="aggregate_application_constraints",
                )
            ).mappings().all()

            by_type = {str(r["contype"]): r for r in constraint_rows}
            assert sum(int(r["unvalidated_cnt"]) for r in constraint_rows) == 0
            assert int(by_type["p"]["cnt"]) == PHASE_2_SCHEMA_EXPECTATIONS["primary_keys"]
            assert int(by_type["f"]["cnt"]) == PHASE_2_SCHEMA_EXPECTATIONS["foreign_keys"]
            assert (
                int(by_type["f"]["composite_cnt"])
                == PHASE_2_SCHEMA_EXPECTATIONS["composite_foreign_keys"]
            )
            assert int(by_type["u"]["cnt"]) == PHASE_2_SCHEMA_EXPECTATIONS["unique_constraints"]
            assert int(by_type["c"]["cnt"]) == PHASE_2_SCHEMA_EXPECTATIONS["check_constraints"]

            index_rows = (
                await _ro_execute(
                    conn,
                    """
                    SELECT
                        am.amname AS access_method,
                        COUNT(*)::int AS cnt,
                        COUNT(*) FILTER (
                            WHERE NOT i.indisvalid OR NOT i.indisready
                        )::int AS invalid_cnt
                    FROM pg_index i
                    JOIN pg_class idx ON idx.oid = i.indexrelid
                    JOIN pg_class tbl ON tbl.oid = i.indrelid
                    JOIN pg_namespace ns ON ns.oid = tbl.relnamespace
                    JOIN pg_am am ON am.oid = idx.relam
                    WHERE ns.nspname = 'public'
                      AND tbl.relname = ANY(:app_tables)
                      AND NOT i.indisprimary
                      AND NOT EXISTS (
                          SELECT 1
                          FROM pg_constraint c
                          WHERE c.conindid = i.indexrelid
                      )
                    GROUP BY am.amname
                    """,
                    {"app_tables": app_tables},
                    stage="schema_verification",
                    purpose="aggregate_explicit_application_indexes",
                )
            ).mappings().all()

            idx_by_am = {str(r["access_method"]): int(r["cnt"]) for r in index_rows}
            assert sum(int(r["invalid_cnt"]) for r in index_rows) == 0
            assert idx_by_am.get("gist", 0) == PHASE_2_SCHEMA_EXPECTATIONS["explicit_gist_indexes"]
            assert (
                idx_by_am.get("btree", 0) == PHASE_2_SCHEMA_EXPECTATIONS["explicit_btree_indexes"]
            )
            assert sum(idx_by_am.values()) == PHASE_2_SCHEMA_EXPECTATIONS["explicit_indexes_total"]

            spatial_rows = (
                await _ro_execute(
                    conn,
                    """
                    SELECT
                        c.relname AS f_table_name,
                        a.attname AS f_geometry_column,
                        extensions.postgis_typmod_srid(a.atttypmod) AS srid,
                        UPPER(extensions.postgis_typmod_type(a.atttypmod)) AS type
                    FROM pg_class c
                    JOIN pg_namespace n ON n.oid = c.relnamespace
                    JOIN pg_attribute a ON a.attrelid = c.oid AND a.attnum > 0 AND NOT a.attisdropped
                    JOIN pg_type t ON t.oid = a.atttypid
                    JOIN pg_namespace tn ON tn.oid = t.typnamespace
                    WHERE n.nspname = 'public'
                      AND c.relname = ANY(:app_tables)
                      AND tn.nspname = 'extensions'
                      AND t.typname = 'geometry'
                    """,
                    {"app_tables": app_tables},
                    stage="schema_verification",
                    purpose="inspect_postgis_spatial_columns",
                )
            ).mappings().all()
            found_spatial = {
                (str(r["f_table_name"]), str(r["f_geometry_column"])): (
                    int(r["srid"]),
                    str(r["type"]).upper(),
                )
                for r in spatial_rows
            }
            assert found_spatial == PHASE_2_SCHEMA_EXPECTATIONS["spatial_columns"]

            auth_fk = (
                await _ro_execute(
                    conn,
                    """
                    SELECT
                        c.conname,
                        c.confdeltype,
                        c.convalidated,
                        src_att.attname AS src_col,
                        ref_ns.nspname AS ref_schema,
                        ref_tbl.relname AS ref_table,
                        ref_att.attname AS ref_col
                    FROM pg_constraint c
                    JOIN pg_class src_tbl ON src_tbl.oid = c.conrelid
                    JOIN pg_namespace src_ns ON src_ns.oid = src_tbl.relnamespace
                    JOIN pg_attribute src_att
                      ON src_att.attrelid = src_tbl.oid AND src_att.attnum = c.conkey[1]
                    JOIN pg_class ref_tbl ON ref_tbl.oid = c.confrelid
                    JOIN pg_namespace ref_ns ON ref_ns.oid = ref_tbl.relnamespace
                    JOIN pg_attribute ref_att
                      ON ref_att.attrelid = ref_tbl.oid AND ref_att.attnum = c.confkey[1]
                    WHERE src_ns.nspname = 'public'
                      AND src_tbl.relname = 'profiles'
                      AND c.contype = 'f'
                      AND c.conname = 'fk_profiles_id_auth_users'
                    """,
                    stage="schema_verification",
                    purpose="verify_profiles_auth_users_fk",
                )
            ).mappings().one_or_none()
            assert auth_fk is not None
            assert str(auth_fk["src_col"]) == "id"
            assert str(auth_fk["ref_schema"]) == "auth"
            assert str(auth_fk["ref_table"]) == "users"
            assert str(auth_fk["ref_col"]) == "id"
            assert str(auth_fk["confdeltype"]) == "r"  # ON DELETE RESTRICT
            assert auth_fk["convalidated"] is True

    _run_live(_run)


@pytest.mark.skipif(
    not LIVE_DB_ENABLED,
    reason=f"Opt-in live Supabase DB check disabled by default (set {LIVE_DB_ENV_VAR}=1).",
)
def test_live_gis_baseline_identity_and_referential_integrity() -> None:
    """Verify exact V-001 123-record baseline sets, deterministic UUIDv5 IDs, and same-village FKs."""

    async def _run() -> None:
        async with _open_verified_read_only_connection() as conn:
            v_rows = (
                await _ro_execute(
                    conn,
                    "SELECT id, village_code FROM public.villages WHERE village_code = 'V-001'",
                )
            ).mappings().all()
            assert len(v_rows) == EXPECTED_COUNTS["villages"] == 1
            v_id = v_rows[0]["id"]
            assert v_id == deterministic_entity_uuid("V-001", "village", "V-001")

            nodes = (
                await _ro_execute(
                    conn,
                    "SELECT id, village_id, node_code FROM public.road_nodes "
                    "WHERE village_id = :vid AND node_code = ANY(:codes)",
                    {"vid": v_id, "codes": sorted(EXPECTED_ID_SETS["road_nodes"])},
                )
            ).mappings().all()
            assert {str(r["node_code"]) for r in nodes} == EXPECTED_ID_SETS["road_nodes"]
            assert len(nodes) == EXPECTED_COUNTS["road_nodes"] == 34
            node_ids = {r["id"] for r in nodes}
            for r in nodes:
                assert r["village_id"] == v_id
                assert r["id"] == deterministic_entity_uuid("V-001", "road_node", str(r["node_code"]))

            roads = (
                await _ro_execute(
                    conn,
                    "SELECT id, village_id, segment_code, start_node_id, end_node_id "
                    "FROM public.road_segments "
                    "WHERE village_id = :vid AND segment_code = ANY(:codes)",
                    {"vid": v_id, "codes": sorted(EXPECTED_ID_SETS["road_segments"])},
                )
            ).mappings().all()
            assert {str(r["segment_code"]) for r in roads} == EXPECTED_ID_SETS["road_segments"]
            assert len(roads) == EXPECTED_COUNTS["road_segments"] == 48
            road_ids = {r["id"] for r in roads}
            for r in roads:
                assert r["village_id"] == v_id
                assert r["id"] == deterministic_entity_uuid(
                    "V-001", "road_segment", str(r["segment_code"])
                )
                assert r["start_node_id"] != r["end_node_id"]
                assert r["start_node_id"] in node_ids
                assert r["end_node_id"] in node_ids

            facilities = (
                await _ro_execute(
                    conn,
                    "SELECT id, village_id, facility_code, access_node_id "
                    "FROM public.facilities "
                    "WHERE village_id = :vid AND facility_code = ANY(:codes)",
                    {"vid": v_id, "codes": sorted(EXPECTED_ID_SETS["facilities"])},
                )
            ).mappings().all()
            assert {str(r["facility_code"]) for r in facilities} == EXPECTED_ID_SETS["facilities"]
            assert len(facilities) == EXPECTED_COUNTS["facilities"] == 8
            for r in facilities:
                assert r["village_id"] == v_id
                assert r["id"] == deterministic_entity_uuid(
                    "V-001", "facility", str(r["facility_code"])
                )
                assert r["access_node_id"] in node_ids

            landmarks = (
                await _ro_execute(
                    conn,
                    "SELECT id, village_id, landmark_code, node_id "
                    "FROM public.landmarks "
                    "WHERE village_id = :vid AND landmark_code = ANY(:codes)",
                    {"vid": v_id, "codes": sorted(EXPECTED_ID_SETS["landmarks"])},
                )
            ).mappings().all()
            assert {str(r["landmark_code"]) for r in landmarks} == EXPECTED_ID_SETS["landmarks"]
            assert len(landmarks) == EXPECTED_COUNTS["landmarks"] == 10
            for r in landmarks:
                assert r["village_id"] == v_id
                assert r["id"] == deterministic_entity_uuid(
                    "V-001", "landmark", str(r["landmark_code"])
                )
                assert r["node_id"] is None or r["node_id"] in node_ids

            residential = (
                await _ro_execute(
                    conn,
                    "SELECT id, village_id, access_code, node_id "
                    "FROM public.residential_access_points "
                    "WHERE village_id = :vid AND access_code = ANY(:codes)",
                    {"vid": v_id, "codes": sorted(EXPECTED_ID_SETS["residential_access_points"])},
                )
            ).mappings().all()
            assert (
                {str(r["access_code"]) for r in residential}
                == EXPECTED_ID_SETS["residential_access_points"]
            )
            assert len(residential) == EXPECTED_COUNTS["residential_access_points"] == 12
            for r in residential:
                assert r["village_id"] == v_id
                assert r["id"] == deterministic_entity_uuid(
                    "V-001", "residential_access", str(r["access_code"])
                )
                assert r["node_id"] in node_ids

            observations = (
                await _ro_execute(
                    conn,
                    "SELECT id, village_id, observation_code, segment_id "
                    "FROM public.road_observations "
                    "WHERE village_id = :vid AND observation_code = ANY(:codes)",
                    {"vid": v_id, "codes": sorted(EXPECTED_ID_SETS["road_observations"])},
                )
            ).mappings().all()
            assert (
                {str(r["observation_code"]) for r in observations}
                == EXPECTED_ID_SETS["road_observations"]
            )
            assert len(observations) == EXPECTED_COUNTS["road_observations"] == 10
            for r in observations:
                assert r["village_id"] == v_id
                assert r["id"] == deterministic_entity_uuid(
                    "V-001", "observation", str(r["observation_code"])
                )
                assert r["segment_id"] in road_ids

            total_verified = (
                len(v_rows)
                + len(nodes)
                + len(roads)
                + len(facilities)
                + len(landmarks)
                + len(residential)
                + len(observations)
            )
            assert total_verified == 123

    _run_live(_run)


@pytest.mark.skipif(
    not LIVE_DB_ENABLED,
    reason=f"Opt-in live Supabase DB check disabled by default (set {LIVE_DB_ENV_VAR}=1).",
)
def test_live_postgis_spatial_geometry_and_geodesic_integrity() -> None:
    """Verify PostGIS extension, SRID 4326, validity, bbox bounds, node snapping, and geodesic lengths."""

    async def _run() -> None:
        async with _open_verified_read_only_connection() as conn:
            ext_schema = (
                await _ro_execute(
                    conn,
                    "SELECT extnamespace::regnamespace::text "
                    "FROM pg_extension WHERE extname = 'postgis'",
                )
            ).scalar_one_or_none()
            assert ext_schema == "extensions"

            village_row = (
                await _ro_execute(
                    conn,
                    "SELECT id, bounding_box, "
                    "extensions.ST_SRID(center_geom) AS srid, "
                    "extensions.GeometryType(center_geom) AS gtype, "
                    "extensions.ST_IsEmpty(center_geom) AS is_empty, "
                    "extensions.ST_IsValid(center_geom) AS is_valid, "
                    "extensions.ST_X(center_geom) AS lon, "
                    "extensions.ST_Y(center_geom) AS lat "
                    "FROM public.villages WHERE village_code = 'V-001'",
                )
            ).mappings().one()
            v_id = village_row["id"]
            bbox = village_row["bounding_box"]["bbox"]
            min_lon, min_lat, max_lon, max_lat = (
                float(bbox[0]),
                float(bbox[1]),
                float(bbox[2]),
                float(bbox[3]),
            )
            assert -180.0 <= min_lon < max_lon <= 180.0
            assert -90.0 <= min_lat < max_lat <= 90.0
            # Verify pilot village longitudinal bounds exceed latitudinal bounds (no lon/lat swap)
            assert min_lon > max_lat
            assert int(village_row["srid"]) == 4326
            assert str(village_row["gtype"]).upper() == "POINT"
            assert village_row["is_empty"] is False
            assert village_row["is_valid"] is True
            assert min_lon <= float(village_row["lon"]) <= max_lon
            assert min_lat <= float(village_row["lat"]) <= max_lat

            # Point layers checked strictly in SQL so residential coordinates are never logged/returned
            point_layer_specs = (
                ("road_nodes", "node_code", EXPECTED_ID_SETS["road_nodes"]),
                ("facilities", "facility_code", EXPECTED_ID_SETS["facilities"]),
                ("landmarks", "landmark_code", EXPECTED_ID_SETS["landmarks"]),
                (
                    "residential_access_points",
                    "access_code",
                    EXPECTED_ID_SETS["residential_access_points"],
                ),
            )
            for table_name, code_col, expected_codes in point_layer_specs:
                rows = (
                    await _ro_execute(
                        conn,
                        f"""
                        SELECT
                            {code_col} AS code,
                            (extensions.ST_SRID(geom) = 4326) AS srid_ok,
                            (extensions.GeometryType(geom) = 'POINT') AS type_ok,
                            (NOT extensions.ST_IsEmpty(geom)) AS non_empty,
                            extensions.ST_IsValid(geom) AS valid_ok,
                            (
                                extensions.ST_X(geom) BETWEEN :min_lon AND :max_lon
                                AND extensions.ST_Y(geom) BETWEEN :min_lat AND :max_lat
                            ) AS bbox_ok
                        FROM public.{table_name}
                        WHERE village_id = :vid AND {code_col} = ANY(:codes)
                        """,
                        {
                            "vid": v_id,
                            "codes": sorted(expected_codes),
                            "min_lon": min_lon,
                            "max_lon": max_lon,
                            "min_lat": min_lat,
                            "max_lat": max_lat,
                        },
                    )
                ).mappings().all()
                assert len(rows) == len(expected_codes)
                bad = [
                    str(r["code"])
                    for r in rows
                    if not (r["srid_ok"] and r["type_ok"] and r["non_empty"] and r["valid_ok"] and r["bbox_ok"])
                ]
                assert bad == [], f"Spatial validation failures in {table_name}: {bad}"

            road_checks = (
                await _ro_execute(
                    conn,
                    """
                    SELECT
                        r.segment_code AS code,
                        (extensions.ST_SRID(r.geom) = 4326) AS srid_ok,
                        (extensions.GeometryType(r.geom) = 'LINESTRING') AS type_ok,
                        (NOT extensions.ST_IsEmpty(r.geom)) AS non_empty,
                        extensions.ST_IsValid(r.geom) AS valid_ok,
                        (r.length_m > 0) AS length_ok,
                        (r.width_m IS NULL OR r.width_m > 0) AS width_ok,
                        (r.start_node_id <> r.end_node_id) AS nodes_distinct,
                        (
                            extensions.ST_XMin(r.geom) >= :min_lon
                            AND extensions.ST_XMax(r.geom) <= :max_lon
                            AND extensions.ST_YMin(r.geom) >= :min_lat
                            AND extensions.ST_YMax(r.geom) <= :max_lat
                        ) AS bbox_ok,
                        extensions.ST_Distance(
                            CAST(extensions.ST_StartPoint(r.geom) AS extensions.geography),
                            CAST(sn.geom AS extensions.geography)
                        ) AS start_offset_m,
                        extensions.ST_Distance(
                            CAST(extensions.ST_EndPoint(r.geom) AS extensions.geography),
                            CAST(en.geom AS extensions.geography)
                        ) AS end_offset_m,
                        ABS(
                            r.length_m - extensions.ST_Length(CAST(r.geom AS extensions.geography))
                        ) AS length_diff_m
                    FROM public.road_segments r
                    JOIN public.road_nodes sn ON sn.id = r.start_node_id
                    JOIN public.road_nodes en ON en.id = r.end_node_id
                    WHERE r.village_id = :vid AND r.segment_code = ANY(:codes)
                    """,
                    {
                        "vid": v_id,
                        "codes": sorted(EXPECTED_ID_SETS["road_segments"]),
                        "min_lon": min_lon,
                        "max_lon": max_lon,
                        "min_lat": min_lat,
                        "max_lat": max_lat,
                    },
                )
            ).mappings().all()
            assert len(road_checks) == 48
            for r in road_checks:
                code = str(r["code"])
                assert r["srid_ok"] is True, f"{code}: bad SRID"
                assert r["type_ok"] is True, f"{code}: bad GeometryType"
                assert r["non_empty"] is True, f"{code}: empty geometry"
                assert r["valid_ok"] is True, f"{code}: invalid geometry"
                assert r["length_ok"] is True, f"{code}: non-positive length_m"
                assert r["width_ok"] is True, f"{code}: non-positive width_m"
                assert r["nodes_distinct"] is True, f"{code}: self-loop nodes"
                assert r["bbox_ok"] is True, f"{code}: outside V-001 bounding box"
                assert float(r["start_offset_m"]) <= ENDPOINT_NODE_TOLERANCE_M, (
                    f"{code}: start endpoint offset {r['start_offset_m']}m"
                )
                assert float(r["end_offset_m"]) <= ENDPOINT_NODE_TOLERANCE_M, (
                    f"{code}: end endpoint offset {r['end_offset_m']}m"
                )
                assert float(r["length_diff_m"]) <= EXPECTED_GEODESIC_LENGTH_TOLERANCE_M, (
                    f"{code}: geodesic length drift {r['length_diff_m']}m"
                )

    _run_live(_run)


@pytest.mark.skipif(
    not LIVE_DB_ENABLED,
    reason=f"Opt-in live Supabase DB check disabled by default (set {LIVE_DB_ENV_VAR}=1).",
)
def test_live_provenance_evidence_freshness_and_jsonb_nulls() -> None:
    """Verify synthetic provenance, timestamps, SQL NULL JSONB columns, and snapshot baselines.

    Distinguishes:
    - Immutable baseline identity/provenance checks (always true for seeded V-001 rows).
    - Initial-state snapshot checks (OBS-001 simulated_verified, OBS-005 disputed, 5 unknown
      road conditions), guarded so later legitimate human verification ('confirmed'/'rejected')
      does not create brittle regression failures.
    """

    async def _run() -> None:
        async with _open_verified_read_only_connection() as conn:
            # --- 1. Immutable baseline provenance, version, and NULL checks ---
            village = (
                await _ro_execute(
                    conn,
                    "SELECT id, dataset_version, provenance, is_synthetic, "
                    "reference_timestamp, (district IS NULL) AS district_is_sql_null "
                    "FROM public.villages WHERE village_code = 'V-001'",
                )
            ).mappings().one()
            v_id = village["id"]
            assert str(village["dataset_version"]) == "1.0.0"
            assert str(village["provenance"]) == "synthetic"
            assert village["is_synthetic"] is True
            assert village["reference_timestamp"] == BASELINE_REF_TIMESTAMP_UTC
            assert village["district_is_sql_null"] is True

            for tbl_name, code_col, expected_codes in (
                ("road_nodes", "node_code", EXPECTED_ID_SETS["road_nodes"]),
                ("road_segments", "segment_code", EXPECTED_ID_SETS["road_segments"]),
                ("facilities", "facility_code", EXPECTED_ID_SETS["facilities"]),
                ("landmarks", "landmark_code", EXPECTED_ID_SETS["landmarks"]),
                (
                    "residential_access_points",
                    "access_code",
                    EXPECTED_ID_SETS["residential_access_points"],
                ),
                ("road_observations", "observation_code", EXPECTED_ID_SETS["road_observations"]),
            ):
                bad_prov = (
                    await _ro_execute(
                        conn,
                        f"SELECT COUNT(*)::int FROM public.{tbl_name} "
                        f"WHERE village_id = :vid AND {code_col} = ANY(:codes) "
                        "AND (provenance <> 'synthetic' OR is_synthetic IS NOT TRUE)",
                        {"vid": v_id, "codes": sorted(expected_codes)},
                    )
                ).scalar_one()
                assert bad_prov == 0, f"Synthetic provenance violated on {tbl_name}."

            # JSONB SQL NULL (NOT JSON 'null'::jsonb) and nullable field checks on baseline roads
            road_rows = (
                await _ro_execute(
                    conn,
                    "SELECT segment_code, baseline_condition, "
                    "(physical_restrictions IS NULL) AS phys_is_sql_null, "
                    "(observed_at IS NULL) AS observed_at_is_sql_null "
                    "FROM public.road_segments "
                    "WHERE village_id = :vid AND segment_code = ANY(:codes)",
                    {"vid": v_id, "codes": sorted(EXPECTED_ID_SETS["road_segments"])},
                )
            ).mappings().all()
            assert len(road_rows) == 48
            assert all(r["phys_is_sql_null"] is True for r in road_rows)
            assert all(r["observed_at_is_sql_null"] is True for r in road_rows)

            # Five unknown baseline road conditions
            unknown_roads = [r["segment_code"] for r in road_rows if r["baseline_condition"] == "unknown"]
            assert len(unknown_roads) == 5

            # Baseline observations: confidence NULL, preserved historical timestamps, stale metadata
            obs_rows = (
                await _ro_execute(
                    conn,
                    "SELECT observation_code, verification_status, provenance, is_synthetic, "
                    "confidence, observed_at, (report_id IS NULL) AS report_id_null, "
                    "evidence_metadata "
                    "FROM public.road_observations "
                    "WHERE village_id = :vid AND observation_code = ANY(:codes)",
                    {"vid": v_id, "codes": sorted(EXPECTED_ID_SETS["road_observations"])},
                )
            ).mappings().all()
            obs_by_code = {str(r["observation_code"]): r for r in obs_rows}
            assert len(obs_by_code) == 10

            for code, row in obs_by_code.items():
                assert row["confidence"] is None, f"{code}: synthetic confidence must be NULL"
                assert row["report_id_null"] is True
                assert row["observed_at"] is not None and row["observed_at"].tzinfo is not None
                assert row["observed_at"] <= BASELINE_REF_TIMESTAMP_UTC

            # Stale metadata & historical timestamps preserved on OBS-008 / OBS-009
            for stale_code, expected_ts in (
                ("OBS-008", OBS_008_TIMESTAMP_UTC),
                ("OBS-009", OBS_009_TIMESTAMP_UTC),
            ):
                stale_row = obs_by_code[stale_code]
                assert stale_row["observed_at"] == expected_ts
                meta = stale_row["evidence_metadata"] or {}
                assert meta.get("raw_verification_state") == "stale"
                assert meta.get("freshness_status") == "stale"

            # --- 2. Pre-operational initial snapshot checks (safe after later verification) ---
            obs_001_status = str(obs_by_code["OBS-001"]["verification_status"])
            if obs_001_status not in {"confirmed", "rejected"}:
                assert obs_001_status == "simulated_verified"

            obs_005_status = str(obs_by_code["OBS-005"]["verification_status"])
            if obs_005_status not in {"confirmed", "rejected"}:
                assert obs_005_status == "disputed"

    _run_live(_run)


@pytest.mark.skipif(
    not LIVE_DB_ENABLED,
    reason=f"Opt-in live Supabase DB check disabled by default (set {LIVE_DB_ENV_VAR}=1).",
)
def test_live_rls_and_role_privileges_read_only() -> None:
    """Verify RLS activation and zero direct table/column privileges for Supabase API roles.

    Important security note:
    Because owner connections bypass RLS in PostgreSQL, passing SELECT queries in this
    test do NOT demonstrate RLS enforcement for ordinary application users. Phase 3+
    deployment requires a dedicated least-privilege non-owner runtime role (without
    BYPASSRLS) alongside explicit RLS policies and API-layer RBAC checks.
    """

    async def _run() -> None:
        all_locked_tables = list(PHASE_2_SCHEMA_EXPECTATIONS["application_tables"]) + [
            "alembic_version"
        ]
        assert len(all_locked_tables) == PHASE_2_SCHEMA_EXPECTATIONS["rls_locked_tables"]

        async with _open_verified_read_only_connection() as conn:
            rls_and_policy_rows = (
                await _ro_execute(
                    conn,
                    """
                    SELECT
                        c.relname AS table_name,
                        c.relrowsecurity AS rls_enabled,
                        COALESCE(p.policy_count, 0)::int AS policy_count
                    FROM pg_class c
                    JOIN pg_namespace n ON n.oid = c.relnamespace
                    LEFT JOIN (
                        SELECT tablename, COUNT(*)::int AS policy_count
                        FROM pg_policies
                        WHERE schemaname = 'public'
                          AND tablename = ANY(:tables)
                        GROUP BY tablename
                    ) p ON p.tablename = c.relname
                    WHERE n.nspname = 'public'
                      AND c.relname = ANY(:tables)
                    """,
                    {"tables": all_locked_tables},
                    stage="rls_and_privileges",
                    purpose="inspect_rls_status_and_policy_counts",
                )
            ).mappings().all()
            rls_map = {str(r["table_name"]): bool(r["rls_enabled"]) for r in rls_and_policy_rows}
            assert set(rls_map.keys()) == set(all_locked_tables)
            assert all(rls_map.values()), f"RLS disabled on tables: {rls_map}"
            total_policies = sum(int(r["policy_count"]) for r in rls_and_policy_rows)
            assert total_policies == PHASE_2_SCHEMA_EXPECTATIONS["expected_policies"]

            granted_privileges = (
                await _ro_execute(
                    conn,
                    """
                    SELECT
                        r.role_name,
                        t.table_name,
                        p.priv_name,
                        'table' AS scope
                    FROM unnest(CAST(:roles AS text[])) AS r(role_name)
                    CROSS JOIN unnest(CAST(:tables AS text[])) AS t(table_name)
                    CROSS JOIN unnest(CAST(:table_privs AS text[])) AS p(priv_name)
                    WHERE has_table_privilege(
                        r.role_name,
                        'public.' || t.table_name,
                        p.priv_name
                    )
                    UNION ALL
                    SELECT
                        r.role_name,
                        t.table_name,
                        cp.priv_name,
                        'column_any' AS scope
                    FROM unnest(CAST(:roles AS text[])) AS r(role_name)
                    CROSS JOIN unnest(CAST(:tables AS text[])) AS t(table_name)
                    CROSS JOIN unnest(CAST(:col_privs AS text[])) AS cp(priv_name)
                    WHERE has_any_column_privilege(
                        r.role_name,
                        'public.' || t.table_name,
                        cp.priv_name
                    )
                    """,
                    {
                        "roles": ["anon", "authenticated", "service_role"],
                        "tables": all_locked_tables,
                        "table_privs": ["SELECT", "INSERT", "UPDATE", "DELETE"],
                        "col_privs": ["SELECT", "INSERT", "UPDATE", "REFERENCES"],
                    },
                    stage="rls_and_privileges",
                    purpose="inspect_effective_role_table_and_column_privileges",
                )
            ).mappings().all()
            assert granted_privileges == [], (
                f"Unexpected direct role privileges found: {granted_privileges}"
            )

            unexpected_table_acls = (
                await _ro_execute(
                    conn,
                    """
                    SELECT
                        COALESCE(auth_r.rolname, 'PUBLIC') AS grantee,
                        c.relname AS table_name,
                        acl.privilege_type
                    FROM pg_class c
                    JOIN pg_namespace n ON n.oid = c.relnamespace
                    CROSS JOIN LATERAL aclexplode(
                        CASE
                            WHEN c.relacl IS NULL THEN acldefault('r', c.relowner)
                            WHEN cardinality(c.relacl) > 0 THEN c.relacl
                            ELSE CAST(NULL AS aclitem[])
                        END
                    ) AS acl
                    LEFT JOIN pg_roles auth_r ON auth_r.oid = acl.grantee
                    WHERE n.nspname = 'public'
                      AND c.relname = ANY(:tables)
                      AND (
                          acl.grantee = 0
                          OR auth_r.rolname = ANY(CAST(:check_roles AS text[]))
                      )
                    """,
                    {
                        "tables": all_locked_tables,
                        "check_roles": ["anon", "authenticated", "service_role"],
                    },
                    stage="rls_and_privileges",
                    purpose="inspect_table_acl_grants",
                )
            ).mappings().all()
            assert unexpected_table_acls == [], (
                f"Unexpected table ACL grants found: {unexpected_table_acls}"
            )

            unexpected_column_acls = (
                await _ro_execute(
                    conn,
                    """
                    SELECT
                        COALESCE(auth_r.rolname, 'PUBLIC') AS grantee,
                        c.relname AS table_name,
                        a.attname AS column_name,
                        acl.privilege_type
                    FROM pg_class c
                    JOIN pg_namespace n ON n.oid = c.relnamespace
                    JOIN pg_attribute a
                      ON a.attrelid = c.oid AND a.attnum > 0 AND NOT a.attisdropped
                    CROSS JOIN LATERAL aclexplode(
                        CASE
                            WHEN a.attacl IS NOT NULL AND cardinality(a.attacl) > 0 THEN a.attacl
                            ELSE CAST(NULL AS aclitem[])
                        END
                    ) AS acl
                    LEFT JOIN pg_roles auth_r ON auth_r.oid = acl.grantee
                    WHERE n.nspname = 'public'
                      AND c.relname = ANY(:tables)
                      AND (
                          acl.grantee = 0
                          OR auth_r.rolname = ANY(CAST(:check_roles AS text[]))
                      )
                    """,
                    {
                        "tables": all_locked_tables,
                        "check_roles": ["anon", "authenticated", "service_role"],
                    },
                    stage="rls_and_privileges",
                    purpose="inspect_column_acl_grants",
                )
            ).mappings().all()
            assert unexpected_column_acls == [], (
                f"Unexpected column ACL grants found: {unexpected_column_acls}"
            )

    _run_live(_run)
