"""Offline validation tests for GIS seed schemas, counts, IDs, coordinates, and FKs."""

from __future__ import annotations

import copy
import math
import subprocess
from pathlib import Path

import pytest

from database.seed.errors import SeedValidationError
from database.seed.source import PINNED_GIT_COMMIT, LoadedBaselineBundle, load_from_pinned_git
from database.seed.validation import validate_baseline_bundle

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


def _minimal_valid_bundle() -> LoadedBaselineBundle:
    """Self-contained synthetic bundle independent of remote Git branches."""
    return LoadedBaselineBundle(
        source_mode="fixture",
        source_identifier="unit-test-fixture",
        dataset_version="1.0.0",
        checksum_results=(),
        dataset_metadata={"dataset_id": "gaonreach-test", "version": "1.0.0"},
        village={
            "village_id": "V-001",
            "name": "Test Pilot Village",
            "state": "Odisha",
            "country": "India",
            "crs": "EPSG:4326",
            "coordinate_order": ["longitude", "latitude"],
            "is_synthetic": True,
            "provenance": "synthetic",
            "disclaimer": "Synthetic unit test fixture.",
            "reference_timestamp": "2026-12-30T10:00:00+05:30",
            "center": [85.825, 20.293],
            "bounding_box": {
                "bbox": [85.81, 20.28, 85.84, 20.30],
                "min_lon": 85.81,
                "min_lat": 20.28,
                "max_lon": 85.84,
                "max_lat": 20.30,
                "center": [85.825, 20.293],
            },
        },
        nodes={
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "geometry": {"type": "Point", "coordinates": [85.820, 20.290]},
                    "properties": {
                        "id": "N-001",
                        "village_id": "V-001",
                        "name": "Node 1",
                        "node_type": "entrance",
                        "is_entry_point": True,
                        "is_handover_candidate": False,
                        "source": "synthetic",
                        "verification_status": "unverified",
                    },
                },
                {
                    "type": "Feature",
                    "geometry": {"type": "Point", "coordinates": [85.830, 20.295]},
                    "properties": {
                        "id": "N-002",
                        "village_id": "V-001",
                        "name": "Node 2",
                        "node_type": "junction",
                        "is_entry_point": False,
                        "is_handover_candidate": True,
                        "source": "synthetic",
                        "verification_status": "unverified",
                    },
                },
            ],
        },
        roads={
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "geometry": {
                        "type": "LineString",
                        "coordinates": [[85.820, 20.290], [85.830, 20.295]],
                    },
                    "properties": {
                        "id": "R-001",
                        "village_id": "V-001",
                        "name": "Road 1",
                        "start_node_id": "N-001",
                        "end_node_id": "N-002",
                        "length_m": 1180.0,
                        "width_m": None,
                        "surface": None,
                        "road_type": "main_road",
                        "condition": "unknown",
                        "is_bidirectional": True,
                        "is_bridge": False,
                        "waterlogging_prone": False,
                        "drainage_quality": None,
                        "source": "synthetic",
                        "verification_status": "unverified",
                    },
                }
            ],
        },
        facilities={
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "geometry": {"type": "Point", "coordinates": [85.831, 20.296]},
                    "properties": {
                        "id": "F-001",
                        "village_id": "V-001",
                        "name": "Clinic",
                        "category": "health_centre",
                        "access_node_id": "N-002",
                        "description": None,
                        "accessibility_metadata": None,
                        "source": "synthetic",
                        "verification_status": "unverified",
                    },
                }
            ],
        },
        landmarks={
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "geometry": {"type": "Point", "coordinates": [85.821, 20.291]},
                    "properties": {
                        "id": "L-001",
                        "village_id": "V-001",
                        "name": "Banyan",
                        "category": "tree_junction",
                        "node_id": "N-001",
                        "local_aliases": ["Bargad"],
                        "hindi_aliases": ["बरगद"],
                        "description": None,
                        "source": "synthetic",
                        "verification_status": "unverified",
                    },
                }
            ],
        },
        residential_access={
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "geometry": {"type": "Point", "coordinates": [85.829, 20.294]},
                    "properties": {
                        "id": "H-001",
                        "village_id": "V-001",
                        "name": "Household Access A",
                        "cluster": "Cluster A",
                        "node_id": "N-002",
                        "source": "synthetic",
                        "verification_status": "unverified",
                    },
                }
            ],
        },
        observations={
            "village_id": "V-001",
            "reference_timestamp": "2026-12-30T10:00:00+05:30",
            "is_synthetic": True,
            "provenance": "synthetic",
            "observations": [
                {
                    "observation_id": "OBS-008",
                    "segment_id": "R-001",
                    "condition": "unknown",
                    "severity": "unknown",
                    "observed_at": "2026-11-15T10:00:00+05:30",
                    "source_type": "historical_placeholder",
                    "verification_state": "stale",
                    "description": "Stale test observation.",
                    "is_synthetic": True,
                }
            ],
        },
    )


@pytest.mark.skipif(
    not _pinned_commit_available(),
    reason="Pinned GIS commit ae4857a is not present in this clone.",
)
def test_pinned_baseline_passes_strict_123_count_and_id_set_validation() -> None:
    bundle = load_from_pinned_git()
    summary = validate_baseline_bundle(bundle, strict_baseline=True)
    assert summary.total_records == 123
    assert summary.table_counts == {
        "villages": 1,
        "road_nodes": 34,
        "road_segments": 48,
        "facilities": 8,
        "landmarks": 10,
        "residential_access_points": 12,
        "road_observations": 10,
    }
    assert summary.unknown_road_condition_count == 5
    assert summary.stale_observation_codes == ("OBS-008", "OBS-009")
    assert summary.missing_references == 0
    assert summary.geometry_errors == 0


def test_strict_baseline_rejects_missing_duplicate_and_unexpected_identifiers() -> None:
    bundle = _minimal_valid_bundle()
    # Non-strict succeeds with nullable width_m, surface, and unknown condition
    summary = validate_baseline_bundle(bundle, strict_baseline=False)
    assert summary.unknown_road_condition_count == 1
    assert summary.stale_observation_codes == ("OBS-008",)

    # Strict rejects missing records
    with pytest.raises(SeedValidationError, match="expected 34 records"):
        validate_baseline_bundle(bundle, strict_baseline=True)

    # Duplicate ID rejected regardless of strictness
    dup_bundle = copy.deepcopy(bundle)
    dup_bundle.nodes["features"].append(copy.deepcopy(dup_bundle.nodes["features"][0]))
    with pytest.raises(SeedValidationError, match="duplicate external identifiers"):
        validate_baseline_bundle(dup_bundle, strict_baseline=False)

    # Unexpected ID rejected under strict_baseline=True when count matches
    full_nodes = [
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [85.820, 20.290]},
            "properties": {
                "id": f"N-{i:03d}",
                "village_id": "V-001",
                "name": f"Node {i}",
                "node_type": "junction",
                "is_entry_point": False,
                "is_handover_candidate": False,
                "source": "synthetic",
                "verification_status": "unverified",
            },
        }
        for i in range(1, 35)
    ]
    full_nodes[-1]["properties"]["id"] = "N-999"
    unexpected_bundle = copy.deepcopy(bundle)
    unexpected_bundle.nodes["features"] = full_nodes
    with pytest.raises(SeedValidationError, match="N-034.*N-999|identifier set mismatch"):
        validate_baseline_bundle(unexpected_bundle, strict_baseline=True)


@pytest.mark.parametrize(
    ("mutator", "expected_msg"),
    [
        (
            lambda b: b.roads["features"][0]["properties"].__setitem__("start_node_id", "N-999"),
            "missing start_node_id",
        ),
        (
            lambda b: b.roads["features"][0]["properties"].__setitem__("end_node_id", "N-001"),
            "self-loop",
        ),
        (
            lambda b: b.facilities["features"][0]["properties"].__setitem__("access_node_id", "N-999"),
            "missing access_node_id",
        ),
        (
            lambda b: b.roads["features"][0]["geometry"].__setitem__(
                "coordinates", [[85.821, 20.291], [85.830, 20.295]]
            ),
            "start vertex does not match start_node_id",
        ),
        (
            lambda b: b.observations["observations"][0].__setitem__("segment_id", "R-999"),
            "missing segment_id",
        ),
        (
            lambda b: b.nodes["features"][0]["properties"].__setitem__("village_id", "V-999"),
            "cross-village",
        ),
        (
            lambda b: b.nodes["features"][0]["geometry"].__setitem__("coordinates", [181.0, 20.29]),
            "out of range",
        ),
        (
            lambda b: b.nodes["features"][0]["geometry"].__setitem__("coordinates", [85.82, 91.0]),
            "out of range",
        ),
        (
            lambda b: b.nodes["features"][0]["geometry"].__setitem__("coordinates", [math.nan, 20.29]),
            "finite real numbers",
        ),
        (
            lambda b: b.nodes["features"][0]["geometry"].__setitem__("coordinates", [20.290, 85.820]),
            "lat, lon",
        ),
        (
            lambda b: b.nodes["features"][0]["geometry"].__setitem__("type", "Polygon"),
            "expected Point geometry",
        ),
        (
            lambda b: b.roads["features"][0]["geometry"].__setitem__("coordinates", [[85.820, 20.290]]),
            "at least 2 vertices",
        ),
        (
            lambda b: b.roads["features"][0]["geometry"].__setitem__(
                "coordinates", [[85.820, 20.290], [85.820, 20.290]]
            ),
            "duplicate consecutive vertex",
        ),
        (
            lambda b: b.roads["features"][0]["properties"].__setitem__("length_m", 0),
            "length_m must be > 0",
        ),
        (
            lambda b: b.roads["features"][0]["properties"].__setitem__("width_m", -1.5),
            "width_m must be NULL or > 0",
        ),
        (
            lambda b: b.roads["features"][0]["properties"].__setitem__("road_type", "highway"),
            "invalid road_type",
        ),
        (
            lambda b: b.observations["observations"][0].__setitem__("observed_at", "2026-12-30T10:00:00"),
            "timezone offset",
        ),
    ],
)
def test_semantic_geospatial_relational_enum_and_timestamp_rejections(
    mutator, expected_msg: str
) -> None:
    bundle = _minimal_valid_bundle()
    mutator(bundle)
    with pytest.raises(SeedValidationError, match=expected_msg):
        validate_baseline_bundle(bundle, strict_baseline=False)
