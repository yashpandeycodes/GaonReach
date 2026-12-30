"""Tests for reachability.py and access_boundary.py."""

from __future__ import annotations

from datetime import datetime

from app.routing.access_boundary import detect_access_boundary
from app.routing.reachability import (
    analyze_reachability,
    get_reachable_facilities,
    get_reachable_nodes,
    get_reachable_residential_points,
    get_unreachable_nodes,
)
from app.routing.routing_engine import RoutingEngine
from app.routing.suitability_adapter import MockSuitabilityProvider

DEMO_REF_TIME = datetime.fromisoformat("2026-12-30T10:00:00+05:30")


def test_reachability_bridge_closure_and_restoration() -> None:
    engine = RoutingEngine.from_dataset()
    mock_assessments = MockSuitabilityProvider.from_file().get_assessments()

    full_reach = analyze_reachability(
        engine.road_graph,
        "N-001",
        vehicle="two_wheeler",
        assessments=mock_assessments,
        reference_time=DEMO_REF_TIME,
    )
    assert len(full_reach["reachable_node_ids"]) == 34
    assert full_reach["unreachable_node_ids"] == []
    assert "F-007" in full_reach["reachable_facility_ids"]

    closed_reach = analyze_reachability(
        engine.road_graph,
        "N-001",
        vehicle="ambulance",
        assessments=mock_assessments,
        excluded_segment_ids=["R-007"],
        reference_time=DEMO_REF_TIME,
    )
    assert "F-007" in closed_reach["unreachable_facility_ids"]
    for east_node in ("N-008", "N-029", "N-030", "N-031", "N-032"):
        assert east_node in closed_reach["unreachable_node_ids"]

    # Convenience helpers
    assert "N-001" in get_reachable_nodes(engine.road_graph, "N-001")
    assert "N-030" in get_unreachable_nodes(engine.road_graph, "N-001", excluded_segment_ids=["R-007"])
    assert "F-001" in get_reachable_facilities(engine.road_graph, "N-001")
    assert len(get_reachable_residential_points(engine.road_graph, "N-001")) > 0


def test_boundary_detection_isolates_relevant_edges() -> None:
    engine = RoutingEngine.from_dataset()
    mock_assessments = MockSuitabilityProvider.from_file().get_assessments()

    # R-035 restricts ambulance to N-027 from N-026
    b_r035 = detect_access_boundary(
        engine.road_graph,
        "N-001",
        "N-027",
        vehicle="ambulance",
        assessments=mock_assessments,
        reference_time=DEMO_REF_TIME,
    )
    assert b_r035["destination_reachable"] is False
    assert b_r035["is_unique_bottleneck"] is True
    assert b_r035["boundary_edges"][0]["restricted_segment_id"] == "R-035"
    assert b_r035["boundary_edges"][0]["reachable_boundary_node_id"] == "N-026"

    # R-007 closure isolates East Cluster N-030 cleanly at R-007 (not unrelated spurs)
    b_r007 = detect_access_boundary(
        engine.road_graph,
        "N-001",
        "N-030",
        vehicle="ambulance",
        assessments=mock_assessments,
        excluded_segment_ids=["R-007"],
        reference_time=DEMO_REF_TIME,
    )
    assert b_r007["is_unique_bottleneck"] is True
    assert b_r007["boundary_edges"][0]["restricted_segment_id"] == "R-007"
