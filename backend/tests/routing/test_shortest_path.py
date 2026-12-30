"""Tests for Dijkstra, A*, all-pairs equivalence, and independent toy graphs."""

from __future__ import annotations

import math

import pytest

from app.routing.exceptions import RoutingError
from app.routing.graph_builder import build_graph_from_dataset, build_road_graph
from app.routing.interfaces import GeoJSONLineString, GeoJSONPoint, RoadNode, RoadSegment
from app.routing.shortest_path import calculate_shortest_path


def test_independent_toy_graph_known_optimum_and_one_way() -> None:
    nodes = [
        RoadNode(node_id="A", geometry=GeoJSONPoint(coordinates=(85.820, 20.290))),
        RoadNode(node_id="B", geometry=GeoJSONPoint(coordinates=(85.821, 20.290))),
        RoadNode(node_id="C", geometry=GeoJSONPoint(coordinates=(85.822, 20.290))),
    ]
    segs = [
        # Direct edge A->C is longer (500 m) than A->B->C (200 m)
        RoadSegment(
            segment_id="S-DIRECT",
            from_node_id="A",
            to_node_id="C",
            length_m=500.0,
            bidirectional=False,
            geometry=GeoJSONLineString(coordinates=[(85.820, 20.290), (85.822, 20.290)]),
        ),
        RoadSegment(
            segment_id="S-AB",
            from_node_id="A",
            to_node_id="B",
            length_m=100.0,
            bidirectional=False,
            geometry=GeoJSONLineString(coordinates=[(85.820, 20.290), (85.821, 20.290)]),
        ),
        RoadSegment(
            segment_id="S-BC",
            from_node_id="B",
            to_node_id="C",
            length_m=100.0,
            bidirectional=False,
            geometry=GeoJSONLineString(coordinates=[(85.821, 20.290), (85.822, 20.290)]),
        ),
    ]
    g = build_road_graph(nodes, segs)
    res_d = calculate_shortest_path(g, "A", "C", algorithm="dijkstra")
    res_a = calculate_shortest_path(g, "A", "C", algorithm="astar")
    assert res_d["total_distance_m"] == 200.0
    assert res_a["total_distance_m"] == 200.0
    assert res_d["segment_ids"] == ["S-AB", "S-BC"]

    # Reverse C->A blocked by one-way directionality
    res_rev = calculate_shortest_path(g, "C", "A", algorithm="dijkstra")
    assert res_rev["status"] == "no_route"
    assert res_rev["geometry"] is None


def test_documented_demo_routes() -> None:
    g = build_graph_from_dataset()
    # Demo A: Health Centre shortest route
    res_d = calculate_shortest_path(g, "N-001", "N-011", algorithm="dijkstra")
    res_a = calculate_shortest_path(g, "N-001", "N-011", algorithm="astar")
    assert res_d["status"] == "route_found"
    assert res_d["segment_ids"] == ["R-001", "R-002", "R-008", "R-009", "R-011"]
    assert res_d["total_distance_m"] == 969.42
    assert res_a["total_distance_m"] == 969.42

    # Demo B: Excluding R-011 yields wider bypass
    res_b = calculate_shortest_path(g, "N-001", "N-011", excluded_segment_ids=["R-011"])
    assert res_b["total_distance_m"] == 1269.2

    # Demo C: Monsoon detour excluding R-027
    base_c = calculate_shortest_path(g, "N-001", "N-022")
    detour_c = calculate_shortest_path(g, "N-001", "N-022", excluded_segment_ids=["R-027"])
    assert base_c["total_distance_m"] == 976.63
    assert detour_c["total_distance_m"] == 1045.26
    assert "R-027" not in detour_c["segment_ids"]


def test_all_pairs_dijkstra_astar_equivalence() -> None:
    g = build_graph_from_dataset()
    node_ids = sorted(g.graph.nodes)
    expected_pairs = len(node_ids) * (len(node_ids) - 1)
    checked = 0

    for u in node_ids:
        for v in node_ids:
            if u == v:
                continue
            r_d = calculate_shortest_path(g, u, v, algorithm="dijkstra")
            r_a = calculate_shortest_path(g, u, v, algorithm="astar")
            assert r_d["status"] == r_a["status"] == "route_found"
            assert math.isclose(
                r_d["total_distance_m"], r_a["total_distance_m"], abs_tol=0.02
            )
            checked += 1

    assert checked == expected_pairs


def test_edge_cases_unknown_same_and_invalid_algo() -> None:
    g = build_graph_from_dataset()
    same = calculate_shortest_path(g, "N-001", "N-001")
    assert same["status"] == "same_location"
    assert same["total_distance_m"] == 0.0
    assert same["geometry"] is None

    with pytest.raises(RoutingError):
        calculate_shortest_path(g, "NOPE", "N-001")
    with pytest.raises(RoutingError):
        calculate_shortest_path(g, "N-001", "NOPE")
    with pytest.raises(RoutingError):
        calculate_shortest_path(g, "N-001", "N-011", algorithm="bellman_ford")
