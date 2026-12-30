"""Offline Alembic migration infrastructure, SQL generation, RLS, and safety tests."""

from __future__ import annotations

import importlib.util
import io
import re
import socket
import sys
from contextlib import redirect_stdout
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
import pytest
from sqlalchemy import CheckConstraint, ForeignKeyConstraint, UniqueConstraint

import app.models  # noqa: F401
from app.database.base import Base

BACKEND_DIR = Path(__file__).resolve().parents[2]
ALEMBIC_INI_PATH = BACKEND_DIR / "alembic.ini"
ENV_PY_PATH = BACKEND_DIR / "migrations" / "env.py"

EXPECTED_CREATION_ORDER = [
    "villages",
    "profiles",
    "road_nodes",
    "facilities",
    "landmarks",
    "residential_access_points",
    "road_segments",
    "route_history",
    "simulation_history",
    "reports",
    "report_media",
    "road_observations",
    "verifications",
    "ai_analyses",
]


def _make_config(stdout_buf: io.StringIO | None = None) -> Config:
    return Config(str(ALEMBIC_INI_PATH), stdout=stdout_buf or io.StringIO())


def _render_offline_sql(revision_target: str, *, downgrade: bool = False) -> str:
    buf = io.StringIO()
    cfg = _make_config(buf)
    with redirect_stdout(buf):
        if downgrade:
            command.downgrade(cfg, revision_target, sql=True)
        else:
            command.upgrade(cfg, revision_target, sql=True)
    return buf.getvalue()


def _extract_table_block(sql: str, table_name: str) -> str:
    pattern = rf"CREATE TABLE public\.{re.escape(table_name)} \((.*?)\n\);"
    match = re.search(pattern, sql, flags=re.DOTALL)
    assert match is not None, f"Missing CREATE TABLE public.{table_name} in upgrade SQL"
    return match.group(1)


def _load_env_module():
    spec = importlib.util.spec_from_file_location("gaonreach_alembic_env_test", ENV_PY_PATH)
    assert spec is not None and spec.loader is not None
    # Import only helper functions without running top-level context.* execution
    return spec


def test_alembic_configuration_single_head_and_no_credentials() -> None:
    ini_text = ALEMBIC_INI_PATH.read_text(encoding="utf-8")
    assert "sqlalchemy.url =" in ini_text
    assert "postgresql://" not in ini_text
    assert "postgresql+psycopg://" not in ini_text
    assert "password" not in ini_text.lower() or "never store credentials" in ini_text.lower()

    cfg = _make_config()
    script = ScriptDirectory.from_config(cfg)
    heads = script.get_heads()
    assert heads == ["20261230_0001"]

    rev = script.get_revision("20261230_0001")
    assert rev is not None
    assert rev.down_revision is None


def test_offline_sql_generation_requires_no_credentials_env_file_or_network(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("MIGRATION_DATABASE_URL", raising=False)
    monkeypatch.setattr(
        "app.core.config.load_settings",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            AssertionError("Offline mode must not load settings or backend/.env")
        ),
    )

    def _deny_socket(*_args, **_kwargs):
        raise AssertionError("Offline migration generation must not open network sockets")

    monkeypatch.setattr(socket, "create_connection", _deny_socket)

    upgrade_sql = _render_offline_sql("head", downgrade=False)
    downgrade_sql = _render_offline_sql("head:base", downgrade=True)

    assert "BEGIN;" in upgrade_sql
    assert "COMMIT;" in upgrade_sql
    assert "SET LOCAL search_path TO public, extensions;" in upgrade_sql
    assert "INSERT INTO public.alembic_version (version_num) VALUES ('20261230_0001')" in upgrade_sql

    assert "BEGIN;" in downgrade_sql
    assert "COMMIT;" in downgrade_sql
    assert "SET LOCAL search_path TO public, extensions;" in downgrade_sql
    assert "DELETE FROM public.alembic_version WHERE public.alembic_version.version_num = '20261230_0001'" in downgrade_sql


def test_upgrade_sql_matches_orm_tables_columns_order_and_constraints() -> None:
    sql = _render_offline_sql("head", downgrade=False)

    created_tables = re.findall(r"CREATE TABLE public\.([a-z0-9_]+) \(", sql)
    assert created_tables == ["alembic_version", *EXPECTED_CREATION_ORDER]

    # Verify dependency order matches SQLAlchemy sorted_tables
    assert [t.name for t in Base.metadata.sorted_tables] == EXPECTED_CREATION_ORDER

    # Verify ORM-to-migration column alignment on every table
    for table_name in EXPECTED_CREATION_ORDER:
        block = _extract_table_block(sql, table_name)
        orm_cols = set(Base.metadata.tables[table_name].columns.keys())
        sql_cols = {
            line.strip().split()[0]
            for line in block.splitlines()
            if line.strip() and not line.strip().startswith("CONSTRAINT ")
        }
        assert sql_cols == orm_cols, f"Column mismatch on {table_name}: {sql_cols ^ orm_cols}"

    # Verify exact constraint counts (33 ORM FKs + 1 manual Auth FK = 34)
    fk_names = re.findall(r"CONSTRAINT (fk_[A-Za-z0-9_]+)", sql)
    assert len(fk_names) == 34
    assert "fk_profiles_id_auth_users" in fk_names
    assert (
        "ALTER TABLE public.profiles ADD CONSTRAINT fk_profiles_id_auth_users "
        "FOREIGN KEY (id) REFERENCES auth.users(id) ON DELETE RESTRICT;"
    ) in sql

    orm_fks = {
        c.name
        for t in Base.metadata.tables.values()
        for c in t.constraints
        if isinstance(c, ForeignKeyConstraint)
    }
    orm_comp_fks = {
        c.name
        for t in Base.metadata.tables.values()
        for c in t.constraints
        if isinstance(c, ForeignKeyConstraint) and len(c.elements) > 1
    }
    assert len(orm_fks) == 33
    assert len(orm_comp_fks) == 15
    assert orm_fks.issubset(set(fk_names))

    # Verify exact unique and CHECK constraint counts without double-prefixing
    uq_names = re.findall(r"CONSTRAINT (uq_[A-Za-z0-9_]+)", sql)
    ck_names = re.findall(r"CONSTRAINT (ck_[A-Za-z0-9_]+)", sql)
    pk_names = re.findall(r"CONSTRAINT (pk_[A-Za-z0-9_]+)", sql)
    assert len(uq_names) == 13
    assert len(ck_names) == 55
    assert len(pk_names) == 14
    assert [name for name in ck_names if "_ck_" in name] == []

    orm_ck_names = {
        c.name
        for t in Base.metadata.tables.values()
        for c in t.constraints
        if isinstance(c, CheckConstraint)
    }
    assert set(ck_names) == orm_ck_names

    orm_uq_names = {
        c.name
        for t in Base.metadata.tables.values()
        for c in t.constraints
        if isinstance(c, UniqueConstraint)
    }
    assert set(uq_names) == orm_uq_names


def test_upgrade_sql_spatial_columns_indexes_and_simulation_scenarios() -> None:
    sql = _render_offline_sql("head", downgrade=False)

    point_cols = re.findall(r"geometry\(POINT,4326\)", sql)
    line_cols = re.findall(r"geometry\(LINESTRING,4326\)", sql)
    assert len(point_cols) == 6
    assert len(line_cols) == 1

    created_indexes = re.findall(r"CREATE INDEX ([a-z0-9_]+) ON public\.", sql)
    gist_indexes = re.findall(r"CREATE INDEX ([a-z0-9_]+) ON public\.[a-z0-9_]+ USING gist", sql)
    assert len(created_indexes) == 32
    assert len(gist_indexes) == 7
    assert len(set(created_indexes)) == 32

    # All 10 supported database simulation scenario values preserved
    expected_scenarios = (
        "normal",
        "light_rain",
        "moderate_rain",
        "heavy_rain",
        "extreme_rain",
        "waterlogging",
        "localized_waterlogging",
        "bridge_closure",
        "restricted_final_lane",
        "custom_closure",
    )
    sim_block = _extract_table_block(sql, "simulation_history")
    for scenario in expected_scenarios:
        assert f"'{scenario}'" in sim_block


def test_upgrade_sql_enables_rls_revokes_direct_api_access_and_protects_supabase() -> None:
    sql = _render_offline_sql("head", downgrade=False)

    for table_name in [*EXPECTED_CREATION_ORDER, "alembic_version"]:
        assert f"ALTER TABLE public.{table_name} ENABLE ROW LEVEL SECURITY;" in sql
        assert (
            f"REVOKE ALL ON TABLE public.{table_name} "
            "FROM PUBLIC, anon, authenticated, service_role;"
        ) in sql

    assert "USING (true)" not in sql
    assert "WITH CHECK (true)" not in sql
    assert "CREATE POLICY" not in sql
    assert "CREATE EXTENSION" not in sql
    assert "CREATE TABLE auth." not in sql
    assert "CREATE TABLE storage." not in sql
    assert "CREATE TABLE extensions." not in sql
    assert "spatial_ref_sys" not in sql


def test_downgrade_sql_reverses_creation_without_cascade_or_unmanaged_drops() -> None:
    sql = _render_offline_sql("head:base", downgrade=True)

    dropped_tables = re.findall(r"DROP TABLE public\.([a-z0-9_]+);", sql)
    assert dropped_tables == list(reversed(EXPECTED_CREATION_ORDER))

    dropped_indexes = re.findall(r"DROP INDEX public\.([a-z0-9_]+);", sql)
    assert len(dropped_indexes) == 32
    assert len(set(dropped_indexes)) == 32

    assert "ALTER TABLE public.profiles DROP CONSTRAINT fk_profiles_id_auth_users;" in sql
    assert "CASCADE" not in sql.upper()
    assert "DROP SCHEMA" not in sql.upper()
    assert "DROP EXTENSION" not in sql.upper()
    assert "DROP TABLE auth." not in sql
    assert "DROP TABLE public.alembic_version" not in sql


def test_env_include_object_filters_supabase_schemas_and_manual_auth_fk() -> None:
    env_text = ENV_PY_PATH.read_text(encoding="utf-8")
    assert "def include_object" in env_text

    # Execute env.py logic in isolation with mocked offline alembic.context
    import alembic.context as real_ctx
    from types import SimpleNamespace

    captured = {}

    class _DummyCtx:
        config = _make_config()

        @staticmethod
        def is_offline_mode():
            return True

        @staticmethod
        def configure(**kwargs):
            captured.update(kwargs)

        @staticmethod
        def begin_transaction():
            class _Noop:
                def __enter__(self):
                    return None

                def __exit__(self, *_a):
                    return False

            return _Noop()

        @staticmethod
        def run_migrations():
            return None

    sys.modules["alembic"].context = _DummyCtx  # type: ignore[attr-defined]
    try:
        ns: dict = {"__file__": str(ENV_PY_PATH)}
        exec(compile(env_text, str(ENV_PY_PATH), "exec"), ns)
    finally:
        sys.modules["alembic"].context = real_ctx  # type: ignore[attr-defined]

    include_obj = ns["include_object"]
    assert include_obj(SimpleNamespace(schema="auth"), "users", "table", True, None) is False
    assert include_obj(SimpleNamespace(schema="storage"), "objects", "table", True, None) is False
    assert include_obj(SimpleNamespace(schema="extensions"), "spatial_ref_sys", "table", True, None) is False
    assert include_obj(SimpleNamespace(schema="public"), "spatial_ref_sys", "table", True, None) is False
    assert include_obj(SimpleNamespace(schema="public"), "alembic_version", "table", True, None) is False
    assert (
        include_obj(
            SimpleNamespace(schema="public"),
            "fk_profiles_id_auth_users",
            "foreign_key_constraint",
            True,
            None,
        )
        is False
    )
    assert include_obj(SimpleNamespace(schema="public"), "villages", "table", True, object()) is True


def test_env_online_requires_migration_url_and_sanitizes_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    env_text = ENV_PY_PATH.read_text(encoding="utf-8")
    from app.core.config import Settings

    # Ensure missing MIGRATION_DATABASE_URL never falls back to DATABASE_URL
    settings_no_mig = Settings(
        _env_file=None,
        database_url="postgresql+psycopg://runtime_user:runtime_secret@host:5432/postgres",
        migration_database_url=None,
    )
    monkeypatch.setattr("app.core.config.load_settings", lambda *_a, **_k: settings_no_mig)

    import alembic.context as real_ctx

    class _OnlineDummyCtx:
        config = _make_config()

        @staticmethod
        def is_offline_mode():
            return False

    sys.modules["alembic"].context = _OnlineDummyCtx  # type: ignore[attr-defined]
    try:
        with pytest.raises(RuntimeError, match="MIGRATION_DATABASE_URL"):
            exec(compile(env_text, str(ENV_PY_PATH), "exec"), {"__file__": str(ENV_PY_PATH)})
    finally:
        sys.modules["alembic"].context = real_ctx  # type: ignore[attr-defined]

    # Verify percent-encoded password + NullPool + SSL params pass directly to create_engine
    seen_engine_calls: list[tuple[str, dict]] = []
    secret_pw = "p%40ss%23word!"
    settings_with_mig = Settings(
        _env_file=None,
        migration_database_url=(
            f"postgresql+psycopg://mig_user:{secret_pw}@db.example.supabase.co:5432/postgres"
            "?sslmode=verify-full&sslrootcert=D:/GaonReach/backend/prod-ca-2021.crt"
        ),
    )
    monkeypatch.setattr("app.core.config.load_settings", lambda *_a, **_k: settings_with_mig)

    class _FakeConn:
        def execute(self, *_args, **_kwargs):
            return None

        def begin(self):
            class _Tx:
                def __enter__(self):
                    return None

                def __exit__(self, *_a):
                    return False

            return _Tx()

    class _FakeEngine:
        def connect(self):
            class _CtxMgr:
                def __enter__(self):
                    return _FakeConn()

                def __exit__(self, *_a):
                    return False

            return _CtxMgr()

        def dispose(self):
            return None

    def _fake_create_engine(url: str, **kwargs):
        seen_engine_calls.append((url, kwargs))
        raise OSError(f"failed connecting to {url}")

    monkeypatch.setattr("sqlalchemy.create_engine", _fake_create_engine)

    sys.modules["alembic"].context = _OnlineDummyCtx  # type: ignore[attr-defined]
    try:
        with pytest.raises(RuntimeError) as exc_info:
            exec(compile(env_text, str(ENV_PY_PATH), "exec"), {"__file__": str(ENV_PY_PATH)})
    finally:
        sys.modules["alembic"].context = real_ctx  # type: ignore[attr-defined]

    assert secret_pw not in str(exc_info.value)
    assert "mig_user" not in str(exc_info.value)
    assert len(seen_engine_calls) == 1
    passed_url, passed_kwargs = seen_engine_calls[0]
    assert secret_pw in passed_url
    assert "sslmode=verify-full" in passed_url
    assert passed_kwargs["poolclass"].__name__ == "NullPool"
    assert passed_kwargs["echo"] is False
