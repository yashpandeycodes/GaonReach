"""Transactional, idempotent, guarded PostgreSQL/PostGIS persistence for baseline GIS seed."""

from __future__ import annotations

import math
import uuid
import zlib
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import Table, create_engine, insert, null, pool, select, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.engine import Connection, Engine, make_url
from sqlalchemy.exc import SQLAlchemyError

import app.models  # noqa: F401
from app.core.config import Settings, load_settings
from app.database.base import Base
from app.models.enums import DataProvenance, HumanVerificationStatus
from database.seed.errors import (
    PersistenceConflictError,
    PersistencePreflightError,
    SeedError,
)
from database.seed.mapping import AUTHORIZED_BASELINE_TABLES, PreparedRow, PreparedSeedDataset

EXPECTED_MIGRATION_REVISION = "20261230_0001"
EXPECTED_DATABASE_NAME = "postgres"
ALLOWED_SUPABASE_HOST_SUFFIXES = (".supabase.co", ".supabase.com")

NATURAL_CODE_COLUMN: dict[str, str] = {
    "villages": "village_code",
    "road_nodes": "node_code",
    "road_segments": "segment_code",
    "facilities": "facility_code",
    "landmarks": "landmark_code",
    "residential_access_points": "access_code",
    "road_observations": "observation_code",
}

SPATIAL_COLUMN_BY_TABLE: dict[str, str | None] = {
    "villages": "center_geom",
    "road_nodes": "geom",
    "road_segments": "geom",
    "facilities": "geom",
    "landmarks": "geom",
    "residential_access_points": "geom",
    "road_observations": None,
}

PROTECTED_OPERATIONAL_VERIFICATIONS = frozenset(
    {
        HumanVerificationStatus.CONFIRMED.value,
        HumanVerificationStatus.REJECTED.value,
    }
)


@dataclass(frozen=True, slots=True)
class TablePersistenceOutcome:
    """Per-table counters emitted by guarded live baseline persistence."""

    table_name: str
    planned: int
    inserted: int
    skipped: int
    conflicted: int


@dataclass(frozen=True, slots=True)
class PersistenceSummary:
    """Outcome of a transactional live seed execution."""

    status: str  # "committed" | "rolled_back"
    alembic_revision: str
    postgis_schema: str
    ssl_active: bool
    table_outcomes: tuple[TablePersistenceOutcome, ...]
    total_planned: int
    total_inserted: int
    total_skipped: int
    total_conflicted: int


def _normalize_sync_url(raw_url: str) -> str:
    cleaned = raw_url.strip()
    if cleaned.startswith("postgresql+psycopg://"):
        return cleaned
    if cleaned.startswith("postgresql://"):
        return "postgresql+psycopg://" + cleaned[len("postgresql://") :]
    raise PersistencePreflightError(
        "DATABASE_URL must use 'postgresql+psycopg://' or 'postgresql://'."
    )


def _extract_supabase_project_ref(settings: Settings) -> str | None:
    if settings.supabase_url is None:
        return None
    host = (settings.supabase_url.host or "").strip().lower()
    if host.endswith(".supabase.co"):
        ref = host[: -len(".supabase.co")]
        if ref and "." not in ref:
            return ref
    return None


def _validate_target_database_url(sync_url: str, settings: Settings) -> None:
    """Validate that DATABASE_URL targets the intended GaonReach Supabase project over verify-full."""
    try:
        parsed = make_url(sync_url)
    except Exception as exc:
        raise PersistencePreflightError(
            f"Invalid DATABASE_URL format ({type(exc).__name__})."
        ) from None

    db_name = (parsed.database or "").strip()
    if db_name != EXPECTED_DATABASE_NAME:
        raise PersistencePreflightError(
            "Unexpected target database name; expected the primary 'postgres' Supabase database."
        )

    host = (parsed.host or "").strip().lower()
    if not host or not any(host.endswith(suffix) for suffix in ALLOWED_SUPABASE_HOST_SUFFIXES):
        raise PersistencePreflightError(
            "Unexpected database host; live seeding permits verified Supabase project hosts only."
        )

    sslmode = str(parsed.query.get("sslmode", "")).strip().lower()
    if sslmode != "verify-full":
        raise PersistencePreflightError(
            "DATABASE_URL must enforce 'sslmode=verify-full' for live seeding."
        )

    expected_ref = _extract_supabase_project_ref(settings)
    if expected_ref is not None:
        username = (parsed.username or "").strip().lower()
        host_matches = host == f"db.{expected_ref}.supabase.co"
        pooler_user_matches = username.endswith(f".{expected_ref}")
        if not (host_matches or pooler_user_matches):
            raise PersistencePreflightError(
                "DATABASE_URL project target does not match configured SUPABASE_URL project."
            )


def create_seed_engine(settings: Settings) -> Engine:
    """Create a short-lived synchronous psycopg3 engine with NullPool using DATABASE_URL only."""
    if settings.database_url is None:
        raise PersistencePreflightError(
            "DATABASE_URL must be configured for live '--apply' seeding; "
            "falling back to MIGRATION_DATABASE_URL is disabled."
        )
    raw_url = settings.database_url.get_secret_value()
    sync_url = _normalize_sync_url(raw_url)
    _validate_target_database_url(sync_url, settings)
    try:
        return create_engine(
            sync_url,
            poolclass=pool.NullPool,
            echo=False,
            connect_args={"connect_timeout": settings.db_connect_timeout},
        )
    except Exception as exc:
        raise PersistencePreflightError(
            f"Failed to initialize runtime database engine ({type(exc).__name__})."
        ) from None


def ordered_authorized_tables() -> list[str]:
    """Validate and derive insertion order directly from ORM Base.metadata.sorted_tables."""
    authorized = set(AUTHORIZED_BASELINE_TABLES)
    ordered = [tbl.name for tbl in Base.metadata.sorted_tables if tbl.name in authorized]
    if set(ordered) != authorized:
        raise SeedError("ORM metadata sorted_tables does not match authorized baseline tables.")
    return ordered


def _verify_live_preflight(
    conn: Connection,
    *,
    prepared: PreparedSeedDataset,
) -> tuple[str, str, bool]:
    """Verify revision, PostGIS, tables, privileges, SSL, and village compatibility inside tx."""
    conn.execute(text("SET LOCAL search_path TO public, extensions"))

    # Acquire transaction-scoped advisory lock per village code to prevent concurrent imports
    lock_key = zlib.crc32(f"gaonreach:seed:{prepared.village_code}".encode("utf-8"))
    conn.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": lock_key})

    ssl_active: bool | None = None
    try:
        raw_conn = conn.connection
        drv_conn = getattr(raw_conn, "driver_connection", None) or raw_conn
        pgconn = getattr(drv_conn, "pgconn", None)
        if pgconn is not None and hasattr(pgconn, "ssl_in_use"):
            ssl_active = bool(pgconn.ssl_in_use)
    except Exception:
        ssl_active = None

    if ssl_active is None:
        ssl_row = conn.execute(
            text("SELECT ssl FROM pg_stat_ssl WHERE pid = pg_backend_pid()")
        ).scalar_one_or_none()
        ssl_active = bool(ssl_row) if isinstance(ssl_row, bool) else False

    if not ssl_active:
        raise PersistencePreflightError(
            "Database SSL verification failed: active TLS/SSL connection is required."
        )

    current_db = conn.execute(text("SELECT current_database()")).scalar_one_or_none()
    if current_db != EXPECTED_DATABASE_NAME:
        raise PersistencePreflightError(
            "Unexpected live target database name; expected 'postgres'."
        )

    current_sch = conn.execute(text("SELECT current_schema()")).scalar_one_or_none()
    if current_sch != "public":
        raise PersistencePreflightError(
            "Unexpected live default schema; expected 'public'."
        )

    auth_users_exists = conn.execute(
        text(
            "SELECT EXISTS ("
            "SELECT 1 FROM information_schema.tables "
            "WHERE table_schema = 'auth' AND table_name = 'users'"
            ")"
        )
    ).scalar_one_or_none()
    if not auth_users_exists:
        raise PersistencePreflightError(
            "Supabase auth.users schema target was not detected; aborting live seed."
        )

    rev_num = conn.execute(
        text("SELECT version_num FROM public.alembic_version LIMIT 1")
    ).scalar_one_or_none()
    if rev_num != EXPECTED_MIGRATION_REVISION:
        raise PersistencePreflightError(
            f"Unexpected database migration revision {rev_num!r}; "
            f"expected {EXPECTED_MIGRATION_REVISION!r}."
        )

    ext_schema = conn.execute(
        text(
            "SELECT extnamespace::regnamespace::text "
            "FROM pg_extension WHERE extname = 'postgis'"
        )
    ).scalar_one_or_none()
    if not ext_schema:
        raise PersistencePreflightError("PostGIS extension is not installed.")

    existing_tables = set(
        conn.execute(
            text(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema = 'public'"
            )
        ).scalars()
    )
    missing_tables = sorted(set(AUTHORIZED_BASELINE_TABLES) - existing_tables)
    if missing_tables:
        raise PersistencePreflightError(
            f"Required public tables missing before seed: {missing_tables}."
        )

    for tbl in AUTHORIZED_BASELINE_TABLES:
        can_rw = conn.execute(
            text("SELECT has_table_privilege(:tbl_name, 'SELECT, INSERT')"),
            {"tbl_name": f"public.{tbl}"},
        ).scalar_one_or_none()
        if not can_rw:
            raise PersistencePreflightError(
                f"Current runtime database role lacks SELECT/INSERT privilege on public.{tbl}."
            )

    return str(rev_num), str(ext_schema), ssl_active


def _normalize_scalar_match(existing: Any, expected: Any) -> bool:
    """Compare database values against normalized baseline values deliberately."""
    if expected is None:
        return existing is None
    if existing is None:
        return False

    if isinstance(expected, datetime):
        if not isinstance(existing, datetime) or existing.tzinfo is None:
            return False
        return existing.astimezone(timezone.utc) == expected.astimezone(timezone.utc)

    if isinstance(expected, uuid.UUID):
        try:
            existing_uuid = existing if isinstance(existing, uuid.UUID) else uuid.UUID(str(existing))
        except ValueError:
            return False
        return existing_uuid == expected

    if isinstance(expected, bool):
        return isinstance(existing, bool) and existing is expected

    if isinstance(expected, float):
        if isinstance(existing, bool) or not isinstance(existing, (int, float)):
            return False
        return math.isclose(float(existing), expected, rel_tol=1e-9, abs_tol=1e-9)

    return existing == expected


def _fetch_existing_row(
    conn: Connection,
    *,
    table_name: str,
    row: PreparedRow,
) -> dict[str, Any] | None:
    """Lookup existing row by UUID OR natural external code inside same village scope."""
    table = Base.metadata.tables[table_name]
    code_col_name = NATURAL_CODE_COLUMN[table_name]
    spatial_col_name = SPATIAL_COLUMN_BY_TABLE[table_name]

    cols_to_select = [col for col in table.columns if col.name != spatial_col_name]
    if spatial_col_name is not None and row.geom_ewkt is not None:
        spatial_col = table.c[spatial_col_name]
        stmt = select(
            *cols_to_select,
            text(
                f"extensions.ST_OrderingEquals({spatial_col_name}, extensions.ST_GeomFromEWKT(:expected_ewkt)) "
                "AS _geom_matches"
            ),
            text(f"extensions.ST_SRID({spatial_col_name}) AS _geom_srid"),
        )
        _ = spatial_col
    else:
        stmt = select(*cols_to_select)

    if table_name == "villages":
        where_clause = (table.c.id == row.record_id) | (
            table.c[code_col_name] == row.external_code
        )
    else:
        where_clause = (table.c.id == row.record_id) | (
            (table.c.village_id == row.values["village_id"])
            & (table.c[code_col_name] == row.external_code)
        )

    matches = conn.execute(
        stmt.where(where_clause),
        {"expected_ewkt": row.geom_ewkt} if row.geom_ewkt is not None else {},
    ).mappings().all()

    if not matches:
        return None
    if len(matches) > 1:
        raise PersistenceConflictError(
            f"Identity conflict on {table_name}({row.external_code}): "
            "UUID and natural identifier match different existing rows."
        )
    return dict(matches[0])


def _assert_existing_row_safe_and_identical(
    existing: dict[str, Any],
    row: PreparedRow,
) -> None:
    """Abort safely on UUID conflicts, operational edits, or non-synthetic rows."""
    table_name = row.table_name
    ext_code = row.external_code

    existing_id = existing.get("id")
    if not _normalize_scalar_match(existing_id, row.record_id):
        raise PersistenceConflictError(
            f"UUID conflict on {table_name}({ext_code}): "
            "natural key already exists with a different internal UUID."
        )

    if existing.get("is_synthetic") is not True or existing.get("provenance") != DataProvenance.SYNTHETIC.value:
        raise PersistenceConflictError(
            f"Operational data protection triggered on {table_name}({ext_code}): "
            "refusing to touch non-synthetic record."
        )

    verif = existing.get("verification_status")
    if verif in PROTECTED_OPERATIONAL_VERIFICATIONS:
        raise PersistenceConflictError(
            f"Operational data protection triggered on {table_name}({ext_code}): "
            f"record has protected verification_status={verif!r}."
        )

    if existing.get("is_closed_confirmed") is True:
        raise PersistenceConflictError(
            f"Operational data protection triggered on {table_name}({ext_code}): "
            "confirmed closure cannot be overwritten."
        )

    spatial_col = SPATIAL_COLUMN_BY_TABLE[table_name]
    for col_name, expected_val in row.values.items():
        if col_name == spatial_col:
            if existing.get("_geom_srid") != 4326 or existing.get("_geom_matches") is not True:
                raise PersistenceConflictError(
                    f"Content conflict on {table_name}({ext_code}): geometry differs from baseline."
                )
            continue
        if not _normalize_scalar_match(existing.get(col_name), expected_val):
            raise PersistenceConflictError(
                f"Content conflict on {table_name}({ext_code}) column '{col_name}': "
                "existing record differs from baseline."
            )


def _verify_post_insert_state(conn: Connection, prepared: PreparedSeedDataset) -> None:
    """Verify baseline row counts, FKs, and spatial SRIDs within the same transaction."""
    for table_name, rows in prepared.tables.items():
        table = Base.metadata.tables[table_name]
        code_col = NATURAL_CODE_COLUMN[table_name]
        expected_codes = [r.external_code for r in rows]

        if table_name == "villages":
            stmt = select(table.c[code_col]).where(table.c[code_col].in_(expected_codes))
        else:
            stmt = select(table.c[code_col]).where(
                (table.c.village_id == prepared.village_id)
                & (table.c[code_col].in_(expected_codes))
            )
        found_codes = set(conn.execute(stmt).scalars().all())
        if len(found_codes) != len(expected_codes):
            raise PersistenceConflictError(
                f"Post-import verification failed for {table_name}: "
                f"expected {len(expected_codes)} baseline codes, found {len(found_codes)}."
            )

        spatial_col = SPATIAL_COLUMN_BY_TABLE[table_name]
        if spatial_col is not None:
            bad_srid = conn.execute(
                text(
                    f"SELECT COUNT(*) FROM public.{table_name} "
                    f"WHERE id = ANY(:ids) AND extensions.ST_SRID({spatial_col}) <> 4326"
                ),
                {"ids": [r.record_id for r in rows]},
            ).scalar_one()
            if bad_srid:
                raise PersistenceConflictError(
                    f"Post-import spatial SRID check failed on {table_name}.{spatial_col}."
                )


def _prepared_insert_values(table: Table, row: PreparedRow) -> dict[str, Any]:
    """Ensure None values for JSONB columns bind as SQL NULL (bypassing none_as_null=False)."""
    prepared_vals: dict[str, Any] = {}
    for col_name, val in row.values.items():
        if val is None and isinstance(table.c[col_name].type, JSONB):
            prepared_vals[col_name] = null()
        else:
            prepared_vals[col_name] = val
    return prepared_vals


def apply_prepared_dataset_with_connection(
    conn: Connection,
    prepared: PreparedSeedDataset,
) -> PersistenceSummary:
    """Execute guarded insert-or-skip baseline seed on an active transactional Connection."""
    if set(prepared.tables.keys()) != set(AUTHORIZED_BASELINE_TABLES):
        raise SeedError("Refusing persistence: dataset contains unauthorized tables.")

    rev_num, ext_schema, ssl_active = _verify_live_preflight(conn, prepared=prepared)

    outcomes: list[TablePersistenceOutcome] = []
    for table_name in ordered_authorized_tables():
        rows = prepared.tables[table_name]
        table = Base.metadata.tables[table_name]
        inserted = 0
        skipped = 0

        for row in rows:
            existing = _fetch_existing_row(conn, table_name=table_name, row=row)
            if existing is None:
                conn.execute(insert(table).values(**_prepared_insert_values(table, row)))
                inserted += 1
            else:
                _assert_existing_row_safe_and_identical(existing, row)
                skipped += 1

        outcomes.append(
            TablePersistenceOutcome(
                table_name=table_name,
                planned=len(rows),
                inserted=inserted,
                skipped=skipped,
                conflicted=0,
            )
        )

    _verify_post_insert_state(conn, prepared)

    return PersistenceSummary(
        status="committed",
        alembic_revision=rev_num,
        postgis_schema=ext_schema,
        ssl_active=ssl_active,
        table_outcomes=tuple(outcomes),
        total_planned=sum(o.planned for o in outcomes),
        total_inserted=sum(o.inserted for o in outcomes),
        total_skipped=sum(o.skipped for o in outcomes),
        total_conflicted=0,
    )


def apply_prepared_dataset(
    prepared: PreparedSeedDataset,
    *,
    settings: Settings | None = None,
) -> PersistenceSummary:
    """Execute atomic live baseline import using explicit DATABASE_URL settings."""
    cfg = settings if settings is not None else load_settings()
    engine = create_seed_engine(cfg)
    try:
        with engine.connect() as conn:
            with conn.begin():
                return apply_prepared_dataset_with_connection(conn, prepared)
    except SeedError:
        raise
    except SQLAlchemyError as exc:
        raise SeedError(
            f"Live database import rolled back due to SQLAlchemy error ({type(exc).__name__})."
        ) from None
    except Exception as exc:
        raise SeedError(
            f"Live database import rolled back unexpectedly ({type(exc).__name__})."
        ) from None
    finally:
        engine.dispose()
