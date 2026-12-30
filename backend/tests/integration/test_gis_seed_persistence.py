"""Offline CLI dry-run, idempotency, conflict protection, and mocked transaction tests."""

from __future__ import annotations

import copy
import re
import socket
import uuid
from typing import Any

import pytest
from sqlalchemy import insert
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import OperationalError

from app.core.config import Settings
from app.database.base import Base
from app.models.road_segment import RoadSegment
from database.seed.errors import PersistenceConflictError, PersistencePreflightError, SeedError
from database.seed.gis_importer import main as seed_cli_main, run_gis_importer
from database.seed.mapping import map_baseline_bundle
from database.seed.persistence import (
    SPATIAL_COLUMN_BY_TABLE,
    _prepared_insert_values,
    apply_prepared_dataset,
    apply_prepared_dataset_with_connection,
    create_seed_engine,
    ordered_authorized_tables,
)
from tests.integration.test_gis_seed_validation import _minimal_valid_bundle


def _parse_ewkt_ordered(raw: Any) -> tuple[int | None, str, tuple[tuple[float, ...], ...]] | None:
    """Extract SRID, geometry type, and exact ordered coordinate sequence from WKT/EWKT."""
    if raw is None:
        return None
    text_val = getattr(raw, "desc", None)
    if text_val is None:
        text_val = str(raw)
    srid = getattr(raw, "srid", None)
    m_srid = re.match(r"^\s*SRID=(\d+);(.*)$", text_val.strip(), flags=re.IGNORECASE | re.DOTALL)
    if m_srid:
        srid = int(m_srid.group(1))
        wkt_body = m_srid.group(2).strip()
    else:
        wkt_body = text_val.strip()
    m_geom = re.match(r"^([A-Z]+)\s*\((.*)\)$", wkt_body, flags=re.IGNORECASE | re.DOTALL)
    if not m_geom:
        return None
    geom_type = m_geom.group(1).upper()
    coords = tuple(
        tuple(float(tok) for tok in pt.strip().split())
        for pt in m_geom.group(2).split(",")
        if pt.strip()
    )
    return srid, geom_type, coords


class _FakeResult:
    def __init__(self, scalar: Any = None, scalars_list: list | None = None, mappings_list: list | None = None):
        self._scalar = scalar
        self._scalars = scalars_list or []
        self._mappings = mappings_list or []
        self._use_mappings = False

    def scalar_one_or_none(self) -> Any:
        return self._scalar

    def scalar_one(self) -> Any:
        return self._scalar

    def scalars(self) -> _FakeResult:
        self._use_mappings = False
        return self

    def all(self) -> list:
        return self._mappings if self._use_mappings else self._scalars

    def __iter__(self):
        return iter(self._scalars)

    def mappings(self) -> _FakeResult:
        self._use_mappings = True
        return self


class _MockSeedConnection:
    """In-memory connection stub mimicking preflight, lookups, inserts, and verification."""

    def __init__(
        self,
        *,
        existing_rows: dict[str, dict[uuid.UUID, dict[str, Any]]] | None = None,
        ssl_active: bool = True,
        alembic_rev: str = "20261230_0001",
        current_db: str = "postgres",
        current_schema: str = "public",
        auth_users_exists: bool = True,
        raise_on_insert_table: str | None = None,
    ) -> None:
        self.connection = type(
            "_RawConn",
            (),
            {"pgconn": type("_PgConn", (), {"ssl_in_use": ssl_active})()},
        )()
        self.store: dict[str, dict[uuid.UUID, dict[str, Any]]] = existing_rows or {
            tbl: {}
            for tbl in (
                "villages",
                "road_nodes",
                "road_segments",
                "facilities",
                "landmarks",
                "residential_access_points",
                "road_observations",
            )
        }
        self.ssl_active = ssl_active
        self.alembic_rev = alembic_rev
        self.current_db = current_db
        self.current_schema = current_schema
        self.auth_users_exists = auth_users_exists
        self.raise_on_insert_table = raise_on_insert_table
        self.inserted_tables: list[str] = []
        self.insert_count = 0
        self.sql_log: list[str] = []
        self.compiled_inserts: list[tuple[str, str]] = []

    def execute(self, stmt, params: dict | None = None) -> _FakeResult:
        sql_text = str(stmt)
        self.sql_log.append(sql_text)
        params = params or {}

        if "SET LOCAL search_path" in sql_text or "pg_advisory_xact_lock" in sql_text:
            return _FakeResult()
        if "SELECT current_database()" in sql_text:
            return _FakeResult(scalar=self.current_db)
        if "SELECT current_schema()" in sql_text:
            return _FakeResult(scalar=self.current_schema)
        if "table_schema = 'auth'" in sql_text and "table_name = 'users'" in sql_text:
            return _FakeResult(scalar=self.auth_users_exists)
        if "FROM public.alembic_version" in sql_text:
            return _FakeResult(scalar=self.alembic_rev)
        if "FROM pg_extension" in sql_text:
            return _FakeResult(scalar="extensions")
        if "FROM information_schema.tables" in sql_text:
            return _FakeResult(scalars_list=list(self.store.keys()))
        if "has_table_privilege" in sql_text:
            return _FakeResult(scalar=True)
        if "ST_SRID" in sql_text and "COUNT(*)" in sql_text:
            return _FakeResult(scalar=0)

        # INSERT statements
        if sql_text.startswith("INSERT INTO "):
            tbl = sql_text.split()[2].strip('"').split(".")[-1]
            if self.raise_on_insert_table == tbl:
                raise OperationalError("INSERT", {}, Exception("simulated db write error"))
            compiled = stmt.compile(dialect=postgresql.dialect())
            self.compiled_inserts.append((tbl, str(compiled)))
            vals = compiled.params
            rec = dict(vals)
            for col in Base.metadata.tables[tbl].columns:
                rec.setdefault(col.name, None)
            uid = rec["id"]
            self.store[tbl][uid] = rec
            self.inserted_tables.append(tbl)
            self.insert_count += 1
            return _FakeResult()

        # SELECT lookup / verification
        for tbl_name, rows_by_id in self.store.items():
            if f"FROM {tbl_name}" in sql_text or f"FROM public.{tbl_name}" in sql_text:
                code_key = {
                    "villages": "village_code",
                    "road_nodes": "node_code",
                    "road_segments": "segment_code",
                    "facilities": "facility_code",
                    "landmarks": "landmark_code",
                    "residential_access_points": "access_code",
                    "road_observations": "observation_code",
                }[tbl_name]
                # Post-insert verification uses an IN (...) filter on external codes
                if " IN " in sql_text:
                    codes = [r[code_key] for r in rows_by_id.values()]
                    return _FakeResult(scalars_list=codes)

                cparams = stmt.compile().params
                target_id = next((v for v in cparams.values() if isinstance(v, uuid.UUID)), None)
                target_code = next((v for v in cparams.values() if isinstance(v, str)), None)
                expected_ewkt = params.get("expected_ewkt")
                matched = []
                for r in rows_by_id.values():
                    if r["id"] == target_id or r.get(code_key) == target_code:
                        row_copy = dict(r)
                        sp_col = SPATIAL_COLUMN_BY_TABLE[tbl_name]
                        if sp_col is not None:
                            stored_parsed = _parse_ewkt_ordered(r.get(sp_col))
                            expected_parsed = _parse_ewkt_ordered(expected_ewkt)
                            if stored_parsed is not None and expected_parsed is not None:
                                row_copy["_geom_srid"] = stored_parsed[0]
                                row_copy["_geom_matches"] = (
                                    stored_parsed[0] == expected_parsed[0]
                                    and stored_parsed[1] == expected_parsed[1]
                                    and stored_parsed[2] == expected_parsed[2]
                                )
                            else:
                                row_copy["_geom_srid"] = 4326
                                row_copy["_geom_matches"] = True
                        matched.append(row_copy)
                return _FakeResult(mappings_list=matched)

        return _FakeResult()


def test_offline_dry_run_never_loads_env_or_connects_to_database(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "app.core.config.load_settings",
        lambda *_a, **_k: (_ for _ in ()).throw(AssertionError("Dry-run must not load .env")),
    )
    monkeypatch.setattr(
        socket,
        "create_connection",
        lambda *_a, **_k: (_ for _ in ()).throw(AssertionError("Dry-run must not open sockets")),
    )

    result = run_gis_importer(apply=False)
    assert result.mode == "dry_run"
    assert result.total_records == 123
    assert result.database_connection_attempted is False
    assert result.database_writes_performed is False
    assert seed_cli_main(["--dry-run", "--json"]) == 0


def test_cli_requires_matching_confirm_for_apply_and_blocks_ambiguous_flags(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with pytest.raises(SystemExit) as exc_missing:
        seed_cli_main(["--apply"])
    assert exc_missing.value.code != 0

    with pytest.raises(SystemExit) as exc_both:
        seed_cli_main(["--dry-run", "--apply", "--confirm", "V-001"])
    assert exc_both.value.code != 0

    # Wrong confirmation identifier rejected before DB call
    assert seed_cli_main(["--apply", "--confirm", "V-999"]) == 1


def test_live_engine_requires_database_url_never_migration_url_and_uses_nullpool() -> None:
    settings_only_mig = Settings(
        _env_file=None,
        database_url=None,
        migration_database_url="postgresql+psycopg://mig:secret@host:5432/postgres",
    )
    with pytest.raises(PersistencePreflightError, match="DATABASE_URL"):
        create_seed_engine(settings_only_mig)

    settings_runtime = Settings(
        _env_file=None,
        database_url=(
            "postgresql+psycopg://app_user:p%40ss@pooler.example.supabase.co:5432/postgres"
            "?sslmode=verify-full&sslrootcert=D:/GaonReach/backend/prod-ca-2021.crt"
        ),
    )
    engine = create_seed_engine(settings_runtime)
    try:
        assert engine.pool.__class__.__name__ == "NullPool"
        assert engine.url.query["sslmode"] == "verify-full"
    finally:
        engine.dispose()


def test_persistence_initial_insert_and_idempotent_noop_repeat() -> None:
    bundle = _minimal_valid_bundle()
    prepared = map_baseline_bundle(bundle)
    conn = _MockSeedConnection()

    # 1st import inserts all 8 fixture rows strictly within authorized tables
    first = apply_prepared_dataset_with_connection(conn, prepared)
    assert first.status == "committed"
    assert first.total_inserted == 8
    assert first.total_skipped == 0
    assert set(conn.inserted_tables) == set(ordered_authorized_tables())
    for forbidden in (
        "profiles",
        "reports",
        "report_media",
        "ai_analyses",
        "verifications",
        "route_history",
        "simulation_history",
    ):
        assert forbidden not in conn.inserted_tables

    # 2nd identical import skips all 8 rows with zero inserts/updates
    conn.insert_count = 0
    second = apply_prepared_dataset_with_connection(conn, prepared)
    assert second.total_inserted == 0
    assert second.total_skipped == 8
    assert conn.insert_count == 0


def test_persistence_protects_operational_records_uuid_conflicts_and_preflight() -> None:
    bundle = _minimal_valid_bundle()
    prepared = map_baseline_bundle(bundle)

    # Non-synthetic record conflict aborts cleanly
    conn_op = _MockSeedConnection()
    apply_prepared_dataset_with_connection(conn_op, prepared)
    road_uid = prepared.tables["road_segments"][0].record_id
    conn_op.store["road_segments"][road_uid]["is_synthetic"] = False
    with pytest.raises(PersistenceConflictError, match="non-synthetic"):
        apply_prepared_dataset_with_connection(conn_op, prepared)

    # Verified operational record (confirmed) aborts cleanly
    conn_verif = _MockSeedConnection()
    apply_prepared_dataset_with_connection(conn_verif, prepared)
    obs_uid = prepared.tables["road_observations"][0].record_id
    conn_verif.store["road_observations"][obs_uid]["verification_status"] = "confirmed"
    with pytest.raises(PersistenceConflictError, match="confirmed"):
        apply_prepared_dataset_with_connection(conn_verif, prepared)

    # Natural ID / UUID conflict aborts cleanly
    conn_uuid = _MockSeedConnection()
    apply_prepared_dataset_with_connection(conn_uuid, prepared)
    old_row = copy.deepcopy(conn_uuid.store["road_nodes"][prepared.tables["road_nodes"][0].record_id])
    new_uid = uuid.uuid4()
    old_row["id"] = new_uid
    del conn_uuid.store["road_nodes"][prepared.tables["road_nodes"][0].record_id]
    conn_uuid.store["road_nodes"][new_uid] = old_row
    with pytest.raises(PersistenceConflictError, match="UUID conflict"):
        apply_prepared_dataset_with_connection(conn_uuid, prepared)

    # Content drift on synthetic record aborts instead of overwriting
    conn_drift = _MockSeedConnection()
    apply_prepared_dataset_with_connection(conn_drift, prepared)
    conn_drift.store["road_segments"][road_uid]["name"] = "Manually Edited Road Name"
    with pytest.raises(PersistenceConflictError, match="Content conflict"):
        apply_prepared_dataset_with_connection(conn_drift, prepared)

    # Preflight blocks non-SSL and wrong migration revision
    conn_no_ssl = _MockSeedConnection(ssl_active=False)
    with pytest.raises(PersistencePreflightError, match="SSL verification"):
        apply_prepared_dataset_with_connection(conn_no_ssl, prepared)

    conn_bad_rev = _MockSeedConnection(alembic_rev="wrong_rev")
    with pytest.raises(PersistencePreflightError, match="migration revision"):
        apply_prepared_dataset_with_connection(conn_bad_rev, prepared)


def test_apply_prepared_dataset_rolls_back_and_disposes_engine_on_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle = _minimal_valid_bundle()
    prepared = map_baseline_bundle(bundle)
    state = {"rolled_back": False, "committed": False, "disposed": False}

    class _Tx:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, *_args):
            if exc_type is not None:
                state["rolled_back"] = True
            else:
                state["committed"] = True
            return False

    class _TxConn:
        def __init__(self) -> None:
            self.inner = _MockSeedConnection(raise_on_insert_table="road_segments")
            self.connection = self.inner.connection

        def begin(self):
            return _Tx()

        def execute(self, stmt, params=None):
            return self.inner.execute(stmt, params)

        def __enter__(self):
            return self

        def __exit__(self, *_a):
            return False

    class _FakeEngine:
        def connect(self):
            return _TxConn()

        def dispose(self):
            state["disposed"] = True

    monkeypatch.setattr("database.seed.persistence.create_seed_engine", lambda *_a, **_k: _FakeEngine())

    with pytest.raises(SeedError, match="rolled back"):
        apply_prepared_dataset(prepared, settings=Settings(_env_file=None))

    assert state["rolled_back"] is True
    assert state["committed"] is False
    assert state["disposed"] is True


def test_existing_row_spatial_check_uses_st_ordering_equals_and_detects_vertex_changes() -> None:
    bundle = _minimal_valid_bundle()
    prepared = map_baseline_bundle(bundle)
    road_row = prepared.tables["road_segments"][0]
    road_uid = road_row.record_id

    # Reversed vertex order on existing LineString must conflict
    conn_rev = _MockSeedConnection()
    apply_prepared_dataset_with_connection(conn_rev, prepared)
    # Verify query explicitly uses extensions.ST_OrderingEquals (and not ST_Equals) + extensions.ST_SRID
    spatial_selects = [q for q in conn_rev.sql_log if "ST_OrderingEquals" in q]
    assert spatial_selects, "Expected extensions.ST_OrderingEquals in existing-row spatial lookup SQL."
    assert all("extensions.ST_OrderingEquals" in q and "extensions.ST_SRID" in q for q in spatial_selects)
    assert all("ST_Equals(" not in q for q in conn_rev.sql_log)

    orig_parsed = _parse_ewkt_ordered(road_row.geom_ewkt)
    assert orig_parsed is not None and len(orig_parsed[2]) >= 2
    reversed_coords = ", ".join(
        f"{pt[0]} {pt[1]}" for pt in reversed(orig_parsed[2])
    )
    conn_rev.store["road_segments"][road_uid]["geom"] = f"SRID=4326;LINESTRING({reversed_coords})"
    with pytest.raises(PersistenceConflictError, match="geometry differs from baseline"):
        apply_prepared_dataset_with_connection(conn_rev, prepared)

    # Extra collinear intermediate vertex on existing LineString must also conflict
    conn_mid = _MockSeedConnection()
    apply_prepared_dataset_with_connection(conn_mid, prepared)
    p0, p1 = orig_parsed[2][0], orig_parsed[2][-1]
    mid_lon = (p0[0] + p1[0]) / 2.0
    mid_lat = (p0[1] + p1[1]) / 2.0
    mid_coords = f"{p0[0]} {p0[1]}, {mid_lon} {mid_lat}, {p1[0]} {p1[1]}"
    conn_mid.store["road_segments"][road_uid]["geom"] = f"SRID=4326;LINESTRING({mid_coords})"
    with pytest.raises(PersistenceConflictError, match="geometry differs from baseline"):
        apply_prepared_dataset_with_connection(conn_mid, prepared)


def test_prepared_insert_values_persists_jsonb_none_as_sql_null() -> None:
    bundle = _minimal_valid_bundle()
    prepared = map_baseline_bundle(bundle)

    road_row = prepared.tables["road_segments"][0]
    assert RoadSegment.__table__.c.physical_restrictions.type.none_as_null is False
    assert road_row.values["physical_restrictions"] is None

    # Default SQLAlchemy insert without _prepared_insert_values would bind Python None -> 'null'::jsonb
    raw_compiled = insert(RoadSegment.__table__).values(**road_row.values).compile(
        dialect=postgresql.dialect()
    )
    assert "physical_restrictions" in raw_compiled.params
    assert raw_compiled.params["physical_restrictions"] is None

    # _prepared_insert_values binds sqlalchemy.null() so PostgreSQL receives literal SQL NULL
    road_vals = _prepared_insert_values(RoadSegment.__table__, road_row)
    road_compiled = insert(RoadSegment.__table__).values(**road_vals).compile(
        dialect=postgresql.dialect()
    )
    assert "physical_restrictions" not in road_compiled.params
    assert "NULL" in str(road_compiled)

    conn = _MockSeedConnection()
    apply_prepared_dataset_with_connection(conn, prepared)
    road_sqls = [sql for tbl, sql in conn.compiled_inserts if tbl == "road_segments"]
    assert road_sqls and "NULL" in road_sqls[0]


def test_supabase_target_validation_accepts_expected_and_rejects_unexpected_targets() -> None:
    secret_pw = "super_secret_pw_999"

    # Reject wrong database name, non-Supabase host, weak sslmode, and project ref mismatch
    bad_urls = [
        f"postgresql+psycopg://postgres.myref:{secret_pw}@db.myref.supabase.co:5432/wrongdb?sslmode=verify-full",
        f"postgresql+psycopg://postgres:{secret_pw}@localhost:5432/postgres?sslmode=verify-full",
        f"postgresql+psycopg://postgres:{secret_pw}@db.evil.example.com:5432/postgres?sslmode=verify-full",
        f"postgresql+psycopg://postgres.myref:{secret_pw}@db.myref.supabase.co:5432/postgres?sslmode=require",
    ]
    for bad_url in bad_urls:
        settings = Settings(_env_file=None, DATABASE_URL=bad_url)
        with pytest.raises(PersistencePreflightError) as exc_info:
            create_seed_engine(settings)
        assert secret_pw not in str(exc_info.value)

    mismatched_settings = Settings(
        _env_file=None,
        SUPABASE_URL="https://expectedref.supabase.co",
        DATABASE_URL=f"postgresql+psycopg://postgres.otherref:{secret_pw}@aws-0-ap-south-1.pooler.supabase.com:5432/postgres?sslmode=verify-full",
    )
    with pytest.raises(PersistencePreflightError, match="does not match") as exc_info:
        create_seed_engine(mismatched_settings)
    assert secret_pw not in str(exc_info.value)

    # Valid direct and session pooler targets pass target validation without connecting
    for good_url in (
        f"postgresql+psycopg://postgres:{secret_pw}@db.expectedref.supabase.co:5432/postgres?sslmode=verify-full",
        f"postgresql+psycopg://postgres.expectedref:{secret_pw}@aws-0-ap-south-1.pooler.supabase.com:5432/postgres?sslmode=verify-full",
    ):
        good_settings = Settings(
            _env_file=None,
            SUPABASE_URL="https://expectedref.supabase.co",
            DATABASE_URL=good_url,
        )
        engine = create_seed_engine(good_settings)
        engine.dispose()

    # Live preflight rejects non-postgres db, non-public schema, and missing auth.users
    prepared = map_baseline_bundle(_minimal_valid_bundle())
    with pytest.raises(PersistencePreflightError, match="expected 'postgres'"):
        apply_prepared_dataset_with_connection(_MockSeedConnection(current_db="otherdb"), prepared)
    with pytest.raises(PersistencePreflightError, match="expected 'public'"):
        apply_prepared_dataset_with_connection(_MockSeedConnection(current_schema="custom"), prepared)
    with pytest.raises(PersistencePreflightError, match="auth.users"):
        apply_prepared_dataset_with_connection(_MockSeedConnection(auth_users_exists=False), prepared)
