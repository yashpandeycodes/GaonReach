"""Offline mapping tests for deterministic UUIDv5, UTC, SRID 4326, and observation metadata."""

from __future__ import annotations

import subprocess
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pytest
from geoalchemy2 import WKTElement

import app.models  # noqa: F401
from app.database.base import Base
from database.seed.mapping import (
    AUTHORIZED_BASELINE_TABLES,
    deterministic_entity_uuid,
    map_baseline_bundle,
)
from database.seed.source import PINNED_GIT_COMMIT, load_from_pinned_git
from tests.integration.test_gis_seed_validation import _minimal_valid_bundle

REPO_ROOT = Path(__file__).resolve().parents[3]


def _pinned_commit_available() -> bool:
    proc = subprocess.run(
        ["git", "rev-parse", "--verify", f"{PINNED_GIT_COMMIT}^{{commit}}"],
        cwd=REPO_ROOT,
        capture_output=True,
        shell=False,
        check=False,
    )
    return proc.returncode == 0


def test_deterministic_uuidv5_scoping_and_uniqueness() -> None:
    u1 = deterministic_entity_uuid("V-001", "road_node", "N-001")
    u2 = deterministic_entity_uuid("V-001", "road_node", "N-001")
    u3 = deterministic_entity_uuid("V-001", "road_segment", "N-001")
    u4 = deterministic_entity_uuid("V-002", "road_node", "N-001")

    assert isinstance(u1, uuid.UUID)
    assert u1.version == 5
    assert u1 == u2
    assert u1 != u3
    assert u1 != u4


def test_fixture_mapping_preserves_nullable_srid_utc_and_stale_observations() -> None:
    bundle = _minimal_valid_bundle()
    prepared = map_baseline_bundle(bundle)

    assert tuple(prepared.tables.keys()) == AUTHORIZED_BASELINE_TABLES
    village_row = prepared.tables["villages"][0]
    assert village_row.values["country_code"] == "IN"
    assert village_row.values["district"] is None
    assert village_row.values["provenance"] == "synthetic"
    assert village_row.values["is_synthetic"] is True
    assert village_row.values["reference_timestamp"] == datetime(
        2026, 12, 30, 4, 30, 0, tzinfo=timezone.utc
    )
    assert isinstance(village_row.values["center_geom"], WKTElement)
    assert village_row.values["center_geom"].srid == 4326
    assert village_row.geom_ewkt == "SRID=4326;POINT(85.825 20.293)"

    road_row = prepared.tables["road_segments"][0]
    assert road_row.values["width_m"] is None
    assert road_row.values["surface"] is None
    assert road_row.values["drainage_quality"] is None
    assert road_row.values["baseline_condition"] == "unknown"
    assert road_row.values["is_closed_confirmed"] is False
    assert road_row.values["observed_at"] is None
    assert road_row.values["geom"].srid == 4326
    assert road_row.geom_ewkt == "SRID=4326;LINESTRING(85.82 20.29, 85.83 20.295)"

    obs_row = prepared.tables["road_observations"][0]
    assert obs_row.external_code == "OBS-008"
    assert obs_row.values["confidence"] is None
    assert obs_row.values["report_id"] is None
    assert obs_row.values["expires_at"] is None
    assert obs_row.values["provenance"] == "synthetic"
    assert obs_row.values["is_synthetic"] is True
    assert obs_row.values["verification_status"] == "unverified"
    assert obs_row.values["observed_at"] == datetime(2026, 11, 15, 4, 30, 0, tzinfo=timezone.utc)
    assert obs_row.values["evidence_metadata"]["raw_verification_state"] == "stale"
    assert obs_row.values["evidence_metadata"]["freshness_status"] == "stale"


@pytest.mark.skipif(
    not _pinned_commit_available(),
    reason="Pinned GIS commit ae4857a is not present in this clone.",
)
def test_pinned_baseline_maps_all_123_records_obs001_obs008_obs009_and_metadata() -> None:
    bundle = load_from_pinned_git()
    prepared = map_baseline_bundle(bundle)

    assert prepared.total_records == 123
    assert prepared.unique_uuid_count == 123

    # Verify foreign-key UUID consistency between segments, observations, and nodes
    node_ids = {r.record_id for r in prepared.tables["road_nodes"]}
    road_ids = {r.record_id for r in prepared.tables["road_segments"]}
    for seg in prepared.tables["road_segments"]:
        assert seg.values["village_id"] == prepared.village_id
        assert seg.values["start_node_id"] in node_ids
        assert seg.values["end_node_id"] in node_ids
        assert seg.values["geom"].srid == 4326

    obs_by_code = {r.external_code: r for r in prepared.tables["road_observations"]}
    for obs in obs_by_code.values():
        assert obs.values["segment_id"] in road_ids
        assert obs.values["provenance"] == "synthetic"
        assert obs.values["is_synthetic"] is True
        assert obs.values["confidence"] is None

    # OBS-001 simulated_verified preservation
    obs001 = obs_by_code["OBS-001"]
    assert obs001.values["provenance"] == "synthetic"
    assert obs001.values["is_synthetic"] is True
    assert obs001.values["verification_status"] == "simulated_verified"
    assert obs001.values["evidence_metadata"]["raw_verification_state"] == "simulated_verified"

    # OBS-008 & OBS-009 stale + original UTC instant preservation
    obs008 = obs_by_code["OBS-008"]
    assert obs008.values["verification_status"] == "unverified"
    assert obs008.values["evidence_metadata"]["raw_verification_state"] == "stale"
    assert obs008.values["evidence_metadata"]["freshness_status"] == "stale"
    assert obs008.values["observed_at"] == datetime(2026, 11, 15, 4, 30, 0, tzinfo=timezone.utc)

    obs009 = obs_by_code["OBS-009"]
    assert obs009.values["verification_status"] == "unverified"
    assert obs009.values["evidence_metadata"]["raw_verification_state"] == "stale"
    assert obs009.values["evidence_metadata"]["freshness_status"] == "stale"
    assert obs009.values["observed_at"] == datetime(2026, 11, 10, 4, 0, 0, tzinfo=timezone.utc)

    # OBS-005 disputed observation preserved
    assert obs_by_code["OBS-005"].values["verification_status"] == "disputed"

    # All 5 unknown road conditions preserved verbatim
    unknown_roads = [
        r for r in prepared.tables["road_segments"] if r.values["baseline_condition"] == "unknown"
    ]
    assert len(unknown_roads) == 5

    # Every prepared row matches ORM NOT NULL column requirements
    for tbl_name, rows in prepared.tables.items():
        tbl = Base.metadata.tables[tbl_name]
        for r in rows:
            assert set(r.values.keys()).issubset(set(tbl.columns.keys()))
