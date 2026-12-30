"""Tests for spatial matching, route geometry, metrics, exclusions, and engine."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.routing.exceptions import InvalidCoordinateError, InvalidNetworkError, RoadSegmentNotFoundError
from app.routing.graph_builder import build_graph_from_dataset
from app.routing.interfaces import GeoJSONPoint
from app.routing.route_geometry import build_route_geometry
from app.routing.route_metrics import compute_route_metrics
from app.routing.route_serialization import to_frontend_route_overlay
from app.routing.routing_engine import RoutingEngine
from app.routing.shortest_path import calculate_shortest_path
from app.routing.spatial_matching import (
    find_nearest_node,
    find_nearest_segment,
    snap_location_to_network,
)


def test_spatial_matching_intermediate_vertex_and_rejection() -> None:
    g = build_graph_from_dataset()
    # Near midpoint/intermediate vertex of R-001 (85.8194, 20.2923)
    seg = find_nearest_segment(g, (85.8194, 20.29232))
    assert seg["segment_id"] == "R-001"
    assert seg["snap_distance_m"] < 5.0
    assert 0.1 < seg["fraction_along_segment"] < 0.9

    node = find_nearest_node(g, (85.8240, 20.2934))
    assert node["node_id"] == "N-004"
    assert node["distance_m"] == 0.0

    combined = snap_location_to_network(g, (85.8240, 20.2934))
    assert combined["nearest_node_id"] == "N-004"

    # Distant location rejected (350 m limit)
    with pytest.raises(InvalidCoordinateError):
        snap_location_to_network(g, (85.90, 20.35), max_distance_m=350.0)


def test_reverse_geometry_continuity_and_gap_detection() -> None:
    g = build_graph_from_dataset()
    fwd = calculate_shortest_path(g, "N-001", "N-011")
    rev = calculate_shortest_path(g, "N-011", "N-001")
    assert fwd["geometry"]["type"] == "LineString"
    assert fwd["geometry"]["coordinates"][0] == list(rev["geometry"]["coordinates"][-1])
    assert fwd["geometry"]["coordinates"][-1] == list(rev["geometry"]["coordinates"][0])
    assert fwd["total_distance_m"] == rev["total_distance_m"]
    assert len(fwd["geometry"]["coordinates"]) > len(fwd["node_ids"])  # intermediate vertices preserved

    # Gap detection
    with pytest.raises(InvalidNetworkError, match="discontinuity"):
        build_route_geometry(
            [
                {"segment_id": "A", "geometry_coords": [[85.82, 20.29], [85.821, 20.29]]},
                {"segment_id": "B", "geometry_coords": [[85.825, 20.295], [85.826, 20.296]]},
            ]
        )


def test_metrics_missing_width_not_treated_as_zero() -> None:
    metrics = compute_route_metrics(
        [
            {"segment_id": "R-A", "length_m": 100.0, "width_m": None, "surface": "gravel", "road_type": "service_road", "condition": "unknown"},
            {"segment_id": "R-B", "length_m": 200.0, "width_m": 4.0, "surface": "paved", "road_type": "main_road", "condition": "normal"},
        ]
    )
    assert metrics["min_known_width_m"] == 4.0
    assert metrics["max_known_width_m"] == 4.0
    assert metrics["weighted_avg_known_width_m"] == 4.0
    assert "missing_width:R-A" in metrics["uncertainty_flags"]
    assert "unknown_condition:R-A" in metrics["uncertainty_flags"]


def test_exclusion_isolation_and_restoration() -> None:
    engine = RoutingEngine.from_dataset()
    base = engine.shortest_route("N-001", "N-030")
    assert base["status"] == "route_found"

    disc = engine.shortest_route("N-001", "N-030", excluded_segment_ids=["R-007"])
    assert disc["status"] == "no_route"
    assert disc["excluded_segment_ids"] == ["R-007"]

    # Baseline restored on subsequent call
    restored = engine.shortest_route("N-001", "N-030")
    assert restored["status"] == "route_found"
    assert restored["total_distance_m"] == base["total_distance_m"]

    with pytest.raises(RoadSegmentNotFoundError):
        engine.shortest_route("N-001", "N-030", excluded_segment_ids=["R-999"])


def test_engine_serialization_and_precomputed_fixture() -> None:
    engine = RoutingEngine.from_dataset()
    res = engine.shortest_route("N-001", "N-011")
    overlay = to_frontend_route_overlay(res)
    assert overlay is not None
    assert overlay["role"] == "reference"
    assert overlay["segmentIds"] == ["R-001", "R-002", "R-008", "R-009", "R-011"]
    assert overlay["totalDistanceM"] == 969.42
    # JSON serializable
    json.dumps(res)

    # Protocol-compatible coordinate call
    proto_res = engine.calculate_shortest_route(
        GeoJSONPoint(coordinates=(85.8185, 20.2922)),
        GeoJSONPoint(coordinates=(85.8244, 20.2966)),
    )
    assert proto_res.status == "route_found"

    # Precomputed index file check
    precomp_path = (
        Path(__file__).resolve().parents[3]
        / "datasets"
        / "gis"
        / "processed"
        / "precomputed_routes.json"
    )
    assert precomp_path.is_file()
    data = json.loads(precomp_path.read_text(encoding="utf-8"))
    assert data["pair_count"] == 1122
    assert data["pairs"]["N-001__N-011"]["m"] == 969.42
