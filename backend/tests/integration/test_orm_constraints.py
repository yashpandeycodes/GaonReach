"""Tests for database check constraints, unique constraints, and deletion policies."""

from __future__ import annotations

import re

from sqlalchemy import CheckConstraint, ForeignKeyConstraint, UniqueConstraint
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable

import app.models  # noqa: F401
from app.database.base import Base
from app.models.enums import SimulationScenarioType


def _check_expressions(table_name: str) -> dict[str, str]:
    tbl = Base.metadata.tables[table_name]
    return {
        c.name: str(c.sqltext)
        for c in tbl.constraints
        if isinstance(c, CheckConstraint) and c.name is not None
    }


def _unique_column_sets(table_name: str) -> set[tuple[str, ...]]:
    tbl = Base.metadata.tables[table_name]
    return {
        tuple(col.name for col in c.columns)
        for c in tbl.constraints
        if isinstance(c, UniqueConstraint)
    }


def test_road_segment_and_observation_invariants() -> None:
    seg_checks = _check_expressions("road_segments")
    assert "length_m > 0" in seg_checks["ck_road_segments_positive_length_m"]
    assert "width_m IS NULL OR width_m > 0" in seg_checks["ck_road_segments_positive_width_m"]
    assert "start_node_id <> end_node_id" in seg_checks["ck_road_segments_no_self_loop"]

    # Parallel segments between same nodes remain allowed
    assert ("village_id", "start_node_id", "end_node_id") not in _unique_column_sets("road_segments")

    obs_checks = _check_expressions("road_observations")
    assert "confidence >= 0.0 AND confidence <= 1.0" in obs_checks["ck_road_observations_confidence_range"]

    ai_checks = _check_expressions("ai_analyses")
    assert "confidence >= 0.0 AND confidence <= 1.0" in ai_checks["ck_ai_analyses_confidence_range"]
    assert "requires_human_verification IS TRUE" in ai_checks["ck_ai_analyses_requires_human_verification"]
    assert "provenance = 'ai_inferred'" in ai_checks["ck_ai_analyses_ai_inferred_provenance"]


def test_village_scoped_gis_uniqueness_constraints() -> None:
    assert ("village_id", "node_code") in _unique_column_sets("road_nodes")
    assert ("village_id", "segment_code") in _unique_column_sets("road_segments")
    assert ("village_id", "facility_code") in _unique_column_sets("facilities")
    assert ("village_id", "landmark_code") in _unique_column_sets("landmarks")
    assert ("village_id", "access_code") in _unique_column_sets("residential_access_points")
    assert ("village_id", "observation_code") in _unique_column_sets("road_observations")


def test_media_lifecycle_and_simulation_isolation_constraints() -> None:
    media_checks = _check_expressions("report_media")
    lifecycle_sql = media_checks["ck_report_media_valid_attachment_lifecycle"]
    assert "attachment_status = 'unattached'" in lifecycle_sql
    assert "attachment_status = 'attached'" in lifecycle_sql
    assert ("storage_bucket", "storage_object_path") in _unique_column_sets("report_media")

    sim_checks = _check_expressions("simulation_history")
    assert "provenance = 'simulated'" in sim_checks["ck_simulation_history_simulation_provenance"]
    assert "is_simulated IS TRUE" in sim_checks["ck_simulation_history_must_be_simulated"]

    # Offline metadata & PostgreSQL DDL inspection (does not execute against live DB)
    scenario_ck = sim_checks["ck_simulation_history_valid_scenario_type"]
    permitted_in_ck = set(re.findall(r"'([^']+)'", scenario_ck))
    expected_union = {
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
    }
    assert permitted_in_ck == expected_union
    assert all(val == val.lower() for val in permitted_in_ck)
    assert len(list(SimulationScenarioType)) == 10
    assert "arbitrary_scenario" not in permitted_in_ck
    assert "flood" not in permitted_in_ck

    sim_table = Base.metadata.tables["simulation_history"]
    ddl_sql = str(CreateTable(sim_table).compile(dialect=postgresql.dialect()))
    assert "CONSTRAINT ck_simulation_history_valid_scenario_type CHECK" in ddl_sql
    for val in expected_union:
        assert f"'{val}'" in ddl_sql

    sim_fks = {
        c.name for c in sim_table.constraints if isinstance(c, ForeignKeyConstraint)
    }
    assert sim_fks == {
        "fk_simulation_history_requester_id_profiles",
        "fk_simulation_history_village_id_villages",
        "fk_sim_history_origin_village",
        "fk_sim_history_dest_village",
    }


def test_audit_retention_uses_restrict_rather_than_destructive_cascades() -> None:
    for table_name in ("reports", "report_media", "ai_analyses", "verifications"):
        tbl = Base.metadata.tables[table_name]
        for fk in tbl.foreign_keys:
            assert fk.ondelete in ("RESTRICT", "SET NULL"), (
                f"Destructive ON DELETE {fk.ondelete} found on {table_name}.{fk.parent.name}"
            )
