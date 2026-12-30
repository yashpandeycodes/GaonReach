"""Offline ORM metadata registration and PostgreSQL DDL compilation tests."""

from __future__ import annotations

import warnings

from sqlalchemy import CheckConstraint, ForeignKeyConstraint, UniqueConstraint
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateIndex, CreateTable

import app.models  # noqa: F401
from app.database.base import Base

EXPECTED_TABLES = {
    "profiles",
    "villages",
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
}


def test_all_expected_models_register_without_external_tables() -> None:
    registered = set(Base.metadata.tables.keys())
    assert registered == EXPECTED_TABLES
    assert len(registered) == 14
    assert "auth.users" not in registered
    assert "spatial_ref_sys" not in registered
    assert "extensions.spatial_ref_sys" not in registered

    for name, table in Base.metadata.tables.items():
        assert len(table.primary_key.columns) >= 1, f"{name} missing primary key"


def test_postgresql_ddl_compiles_cleanly_with_valid_identifiers() -> None:
    pg_dialect = postgresql.dialect()
    seen_constraint_names: set[str] = set()
    seen_index_names: set[str] = set()

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        for table in Base.metadata.sorted_tables:
            ddl_sql = str(CreateTable(table).compile(dialect=pg_dialect))
            assert f"CREATE TABLE {table.name}" in ddl_sql

            for constraint in table.constraints:
                if isinstance(
                    constraint,
                    (UniqueConstraint, CheckConstraint, ForeignKeyConstraint),
                ):
                    cname = constraint.name
                    assert cname is not None and len(cname) <= 63, (
                        f"Constraint {cname!r} on {table.name} invalid or >63 chars"
                    )
                    assert cname not in seen_constraint_names, f"Duplicate constraint {cname}"
                    seen_constraint_names.add(cname)

            for index in table.indexes:
                iname = index.name
                assert iname is not None and len(iname) <= 63, (
                    f"Index {iname!r} on {table.name} invalid or >63 chars"
                )
                assert iname not in seen_index_names, f"Duplicate index {iname}"
                seen_index_names.add(iname)
                idx_sql = str(CreateIndex(index).compile(dialect=pg_dialect))
                assert iname in idx_sql

        # Check all FK targets resolve inside Base.metadata
        for table in Base.metadata.tables.values():
            for fk in table.foreign_keys:
                assert fk.column.table.name in EXPECTED_TABLES, (
                    f"Unresolved FK target {fk.target_fullname!r} on {table.name}"
                )

    sa_warnings = [w for w in caught if "sqlalchemy" in str(w.category).lower()]
    assert sa_warnings == [], f"Unexpected SQLAlchemy warnings: {sa_warnings}"
