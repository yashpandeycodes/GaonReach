"""Tests for alternatives.py (Yen's K-shortest on MultiDiGraph, parallel edges, ranking)."""

from __future__ import annotations

from datetime import datetime

from app.routing.alternatives import calculate_alternative_routes
from app.routing.constants import VehicleCategory
from app.routing.graph_builder import build_graph_from_dataset, build_road_graph
from app.routing.interfaces import GeoJSONLineString, GeoJSONPoint, RoadNode, RoadSegment
from app.routing.route_diversity import DiversityConfig
from app.routing.routing_engine import RoutingEngine
from app.routing.suitability_adapter import MockSuitabilityProvider

DEMO_REF_TIME = datetime.fromisoformat("2026-12-30T10:00:00+05:30")


def _node(nid: str, lon: float, lat: float) -> RoadNode:
    return RoadNode(node_id=nid, geometry=GeoJSONPoint(coordinates=(lon, lat)))


def _seg(
    sid: str,
    u: str,
    v: str,
    length_m: float,
    coords: list[tuple[float, float]],
    *,
    bidirectional: bool = True,
    width_m: float = 4.0,
) -> RoadSegment:
    return RoadSegment(
        segment_id=sid,
        from_node_id=u,
        to_node_id=v,
        length_m=length_m,
        width_m=width_m,
        surface="paved",
        bidirectional=bidirectional,
        geometry=GeoJSONLineString(coordinates=coords),
    )


def test_parallel_edges_and_one_way_in_toy_multigraph() -> None:
    nodes = [_node("A", 85.82, 20.29), _node("B", 85.821, 20.29), _node("C", 85.822, 20.29)]
    segments = [
        _seg("P-1", "A", "B", 100.0, [(85.82, 20.29), (85.821, 20.29)], bidirectional=False),
        _seg("P-2", "A", "B", 120.0, [(85.82, 20.29), (85.8205, 20.2903), (85.821, 20.29)], bidirectional=False),
        _seg("BC", "B", "C", 100.0, [(85.821, 20.29), (85.822, 20.29)], bidirectional=False),
        _seg("AC", "A", "C", 300.0, [(85.82, 20.29), (85.821, 20.2895), (85.822, 20.29)], bidirectional=False),
    ]
    g = build_road_graph(nodes, segments)
    res = calculate_alternative_routes(
        g,
        "A",
        "C",
        vehicle=VehicleCategory.CAR,
        max_alternatives=3,
        diversity_config=DiversityConfig(max_overlap_ratio=0.9, max_alternatives=3),
    )
    assert res["primary_route"]["segment_ids"] == ["P-1", "BC"]
    alt_segs = [a["segment_ids"] for a in res["alternatives"]]
    assert ["P-2", "BC"] in alt_segs
    assert ["AC"] in alt_segs


def test_pilot_alternatives_diversity_and_zero_max() -> None:
    engine = RoutingEngine.from_dataset()
    mock_assessments = MockSuitabilityProvider.from_file().get_assessments()

    bundle = engine.alternative_routes(
        "N-001",
        "N-011",
        vehicle="ambulance",
        assessments=mock_assessments,
        max_alternatives=3,
        reference_time=DEMO_REF_TIME,
    )
    assert bundle["primary_route"]["status"] == "route_found"
    assert len(bundle["alternatives"]) == 3
    for alt in bundle["alternatives"]:
        assert alt["overlap_ratio"] <= 0.80
        assert len(alt["node_ids"]) == len(set(alt["node_ids"]))  # loopless
        assert "R-011" not in alt["segment_ids"]  # vehicle restriction enforced

    zero_bundle = engine.alternative_routes("N-001", "N-011", max_alternatives=0)
    assert zero_bundle["alternatives"] == []

    # Candidate search limit check
    limited = calculate_alternative_routes(
        build_graph_from_dataset(),
        "N-001",
        "N-011",
        vehicle="ambulance",
        max_alternatives=3,
        diversity_config=DiversityConfig(max_candidates=2, max_alternatives=3),
    )
    assert limited["search_metadata"]["candidates_examined"] <= 2


def test_blocked_road_r027_excluded_from_all_alternatives() -> None:
    engine = RoutingEngine.from_dataset()
    res = engine.alternative_routes(
        "N-001",
        "N-022",
        vehicle="two_wheeler",
        excluded_segment_ids=["R-027"],
        max_alternatives=3,
    )
    assert res["primary_route"]["status"] == "route_found"
    assert "R-027" not in res["primary_route"]["segment_ids"]
    for alt in res["alternatives"]:
        assert "R-027" not in alt["segment_ids"]
