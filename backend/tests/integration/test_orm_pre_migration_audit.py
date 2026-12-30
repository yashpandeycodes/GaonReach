"""Pre-migration audit tests for FK target uniqueness, composite deletion, and DDL order."""

from __future__ import annotations

import json
from pathlib import Path

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID

import app.models  # noqa: F401
from app.database.base import Base

REPO_ROOT = Path(__file__).resolve().parents[3]


def _qualifying_unique_column_sets(table) -> list[set[str]]:
    """Return PostgreSQL-eligible PK, UniqueConstraint, and non-partial unique index targets."""
    targets: list[set[str]] = []
    if len(table.primary_key.columns) > 0:
        targets.append({col.name for col in table.primary_key.columns})
    for constraint in table.constraints:
        if isinstance(constraint, UniqueConstraint):
            targets.append({col.name for col in constraint.columns})
    for index in table.indexes:
        pg_opts = index.dialect_options.get("postgresql", {})
        if index.unique and not pg_opts.get("where"):
            targets.append({col.name for col in index.columns})
    return targets


def test_every_foreign_key_targets_postgresql_compatible_unique_key() -> None:
    tables = Base.metadata.tables
    fk_count = 0

    for table_name, table in tables.items():
        for fk in table.constraints:
            if not isinstance(fk, ForeignKeyConstraint):
                continue
            fk_count += 1
            ref_table = fk.referred_table
            assert ref_table.name in tables, (
                f"{table_name}.{fk.name} references external or unknown table {ref_table.name!r}"
            )

            ref_col_names: list[str] = []
            for element in fk.elements:
                src_col = element.parent
                dst_col = element.column
                assert dst_col.name in ref_table.columns, (
                    f"{table_name}.{fk.name} references missing column {ref_table.name}.{dst_col.name}"
                )
                assert str(src_col.type) == str(dst_col.type), (
                    f"Incompatible FK column types on {table_name}.{fk.name}: "
                    f"{src_col.name} ({src_col.type}) vs {dst_col.name} ({dst_col.type})"
                )
                ref_col_names.append(dst_col.name)

            unique_targets = _qualifying_unique_column_sets(ref_table)
            assert set(ref_col_names) in unique_targets, (
                f"{table_name}.{fk.name} -> {ref_table.name}{ref_col_names} "
                "is not backed by a PK, UniqueConstraint, or non-partial unique index"
            )

    assert fk_count == 33


def test_composite_foreign_keys_never_use_unsafe_set_null_on_not_null_columns() -> None:
    for table_name, table in Base.metadata.tables.items():
        for fk in table.constraints:
            if not isinstance(fk, ForeignKeyConstraint):
                continue
            if len(fk.elements) > 1 and fk.ondelete == "SET NULL":
                non_nullable = [col.name for col in fk.columns if not col.nullable]
                assert non_nullable == [], (
                    f"Composite FK {table_name}.{fk.name} uses ON DELETE SET NULL "
                    f"with non-nullable columns {non_nullable}"
                )
            elif len(fk.elements) == 1 and fk.ondelete == "SET NULL":
                col = next(iter(fk.columns))
                assert col.nullable is True, (
                    f"Single-column SET NULL FK {table_name}.{fk.name} requires nullable column"
                )

    expected_restrict_composite = {
        ("reports", "fk_reports_landmark_village"),
        ("road_observations", "fk_observations_report_village"),
        ("route_history", "fk_route_history_origin_village"),
        ("route_history", "fk_route_history_dest_village"),
        ("simulation_history", "fk_sim_history_origin_village"),
        ("simulation_history", "fk_sim_history_dest_village"),
    }
    for table_name, fk_name in expected_restrict_composite:
        fk = next(
            c
            for c in Base.metadata.tables[table_name].constraints
            if isinstance(c, ForeignKeyConstraint) and c.name == fk_name
        )
        assert fk.ondelete == "RESTRICT", (
            f"{table_name}.{fk_name} must use ON DELETE RESTRICT to protect village_id"
        )


def test_profile_id_requires_explicit_supabase_auth_uuid() -> None:
    profile_id = Base.metadata.tables["profiles"].columns["id"]
    assert isinstance(profile_id.type, UUID)
    assert profile_id.primary_key is True
    assert profile_id.nullable is False
    assert profile_id.default is None
    assert profile_id.server_default is None
    assert "auth.users" not in Base.metadata.tables


def test_all_datetime_columns_are_timezone_aware() -> None:
    for table_name, table in Base.metadata.tables.items():
        for col in table.columns:
            if isinstance(col.type, DateTime):
                assert col.type.timezone is True, (
                    f"{table_name}.{col.name} must use timezone-aware DateTime"
                )


def test_media_size_and_failed_route_contracts() -> None:
    media_schema = json.loads(
        (REPO_ROOT / "contracts" / "schemas" / "media.schema.json").read_text(encoding="utf-8")
    )
    contract_max = media_schema["$defs"]["MediaUploadRecord"]["properties"]["size_bytes"]["maximum"]
    assert contract_max == 10485760

    media_table = Base.metadata.tables["report_media"]
    assert media_table.columns["report_id"].nullable is True
    size_ck = next(
        str(c.sqltext)
        for c in media_table.constraints
        if isinstance(c, CheckConstraint) and c.name == "ck_report_media_valid_size_bytes"
    )
    assert f"size_bytes <= {contract_max}" in size_ck

    route_table = Base.metadata.tables["route_history"]
    for nullable_col in (
        "origin_node_id",
        "destination_node_id",
        "total_distance_m",
        "estimated_duration_s",
        "recommended_route_snapshot",
        "handover_snapshot",
    ):
        assert route_table.columns[nullable_col].nullable is True


def test_local_metadata_has_acyclic_migration_creation_order() -> None:
    ordered_names = [table.name for table in Base.metadata.sorted_tables]
    assert len(ordered_names) == 14
    position = {name: idx for idx, name in enumerate(ordered_names)}

    for table in Base.metadata.sorted_tables:
        for fk in table.constraints:
            if isinstance(fk, ForeignKeyConstraint):
                assert position[fk.referred_table.name] < position[table.name], (
                    f"Circular or out-of-order FK dependency: {table.name} -> {fk.referred_table.name}"
                )
