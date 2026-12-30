"""Alembic migration environment for GaonReach.

Supports:
- Credential-free offline PostgreSQL SQL rendering (`--sql`), without loading backend/.env.
- Synchronous online migrations using psycopg 3 + NullPool via MIGRATION_DATABASE_URL.
- Strict exclusion of Supabase-managed schemas (auth, storage, extensions, etc.) and
  protection for manually maintained cross-schema foreign keys (profiles -> auth.users).
"""

from __future__ import annotations

import logging
import sys
from logging.config import fileConfig
from pathlib import Path
from typing import Any

from alembic import context
from sqlalchemy import create_engine, pool, text

# Ensure backend/ is importable regardless of the caller's working directory.
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import app.models  # noqa: E402, F401
from app.core.config import load_settings  # noqa: E402
from app.database.base import Base  # noqa: E402

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

# Defensive silence on SQLAlchemy engine echo to avoid leaking bind values or URLs.
logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)

target_metadata = Base.metadata

OFFLINE_PLACEHOLDER_URL = "postgresql+psycopg://offline-migrations.invalid/postgres"

MANAGED_IGNORED_SCHEMAS = frozenset(
    {
        "auth",
        "storage",
        "extensions",
        "realtime",
        "vault",
        "pgbouncer",
        "pgsodium",
        "supabase_functions",
        "supabase_migrations",
        "graphql",
        "graphql_public",
        "net",
        "cron",
    }
)
EXTENSION_OWNED_TABLES = frozenset(
    {
        "spatial_ref_sys",
        "geometry_columns",
        "geography_columns",
        "raster_columns",
        "raster_overviews",
    }
)
MANUAL_EXTERNAL_CONSTRAINTS = frozenset({"fk_profiles_id_auth_users"})


def include_object(
    object_: Any,
    name: str | None,
    type_: str,
    reflected: bool,
    compare_to: Any,
) -> bool:
    """Restrict Alembic reflection and autogenerate strictly to GaonReach-owned objects."""
    obj_schema = getattr(object_, "schema", None)
    if obj_schema is not None and obj_schema != "public":
        return False

    if type_ == "table":
        if name in EXTENSION_OWNED_TABLES or name == "alembic_version":
            return False
        table_schema = getattr(object_, "schema", None)
        if table_schema in MANAGED_IGNORED_SCHEMAS:
            return False
        return True

    if type_ == "foreign_key_constraint":
        # Protect manually maintained cross-schema FK (profiles.id -> auth.users.id)
        # from being dropped by autogenerate when Base.metadata omits auth.users.
        if reflected and compare_to is None and name in MANUAL_EXTERNAL_CONSTRAINTS:
            return False

    return True


def _normalize_sync_migration_url(raw_url: str) -> str:
    """Normalize direct migration URL to synchronous SQLAlchemy psycopg 3 dialect."""
    cleaned = raw_url.strip()
    if cleaned.startswith("postgresql+psycopg://"):
        return cleaned
    if cleaned.startswith("postgresql://"):
        return "postgresql+psycopg://" + cleaned[len("postgresql://") :]
    raise ValueError(
        "MIGRATION_DATABASE_URL must use 'postgresql+psycopg://' or 'postgresql://'."
    )


def run_migrations_offline() -> None:
    """Render transactional PostgreSQL DDL offline without credentials or .env access."""
    context.configure(
        url=OFFLINE_PLACEHOLDER_URL,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        transactional_ddl=True,
        include_schemas=False,
        include_object=include_object,
        version_table_schema="public",
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Execute migrations against MIGRATION_DATABASE_URL using sync psycopg 3 + NullPool."""
    settings = load_settings()
    if settings.migration_database_url is None:
        raise RuntimeError(
            "MIGRATION_DATABASE_URL must be configured for online Alembic migrations; "
            "falling back to DATABASE_URL is intentionally disabled."
        )

    migration_url = _normalize_sync_migration_url(
        settings.migration_database_url.get_secret_value()
    )

    # Pass URL directly to create_engine (bypasses ConfigParser '%' interpolation issues).
    connectable = None
    try:
        connectable = create_engine(
            migration_url,
            poolclass=pool.NullPool,
            echo=False,
            connect_args={"connect_timeout": settings.db_connect_timeout},
        )
        with connectable.connect() as connection:
            context.configure(
                connection=connection,
                target_metadata=target_metadata,
                transactional_ddl=True,
                include_schemas=False,
                include_object=include_object,
                version_table_schema="public",
                compare_type=True,
            )

            with context.begin_transaction():
                # Ensure transaction-local PostGIS extensions schema resolution
                # without mutating database-wide search_path.
                connection.execute(text("SET LOCAL search_path TO public, extensions"))
                context.run_migrations()
    except Exception as exc:
        # Re-raise sanitized exception without exposing credentials or URLs.
        raise RuntimeError(
            f"Online migration execution failed ({type(exc).__name__})."
        ) from None
    finally:
        if connectable is not None:
            connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
