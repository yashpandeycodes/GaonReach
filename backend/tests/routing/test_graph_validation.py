"""Tests for graph_validation.py (structural errors vs disconnected networks)."""

from __future__ import annotations

from app.routing.graph_builder import build_graph_from_dataset, build_road_graph
from app.routing.graph_validation import compute_graph_statistics, validate_road_graph
from app.routing.interfaces import GeoJSONLineString, GeoJSONPoint, RoadNode, RoadSegment


def test_pilot_graph_valid_and_no_double_counting() -> None:
    g = build_graph_from_dataset()
    report = validate_road_graph(g)
    assert report["valid"] is True
    assert report["errors"] == []
    stats = report["statistics"]
    assert stats["total_unique_nodes"] == 34
    assert stats["total_physical_segments"] == 48
    assert stats["total_directed_edges"] == 96
    assert stats["total_physical_length_m"] == 9853.61
    assert stats["connected_component_count"] == 1
    assert stats["bidirectional_road_count"] == 48
    assert stats["one_way_road_count"] == 0


def test_disconnected_graph_is_structurally_valid_with_warning() -> None:
    nodes = [
        RoadNode(node_id="A", geometry=GeoJSONPoint(coordinates=(85.82, 20.29))),
        RoadNode(node_id="B", geometry=GeoJSONPoint(coordinates=(85.821, 20.29))),
        RoadNode(node_id="C", geometry=GeoJSONPoint(coordinates=(85.825, 20.295))),
    ]
    segs = [
        RoadSegment(
            segment_id="S-1",
            from_node_id="A",
            to_node_id="B",
            length_m=104.0,
            geometry=GeoJSONLineString(coordinates=[(85.82, 20.29), (85.821, 20.29)]),
        )
    ]
    g = build_road_graph(nodes, segs)
    report = validate_road_graph(g)
    assert report["valid"] is True
    assert report["statistics"]["connected_component_count"] == 2
    assert any("Isolated" in w for w in report["warnings"])
    stats = compute_graph_statistics(g)
    assert stats["total_physical_segments"] == 1
