"""Tests for graph_builder.py (bidirectional, one-way, parallel roads, immutability)."""

from __future__ import annotations

import copy

import pytest

from app.routing.dataset_loader import load_complete_network
from app.routing.exceptions import InvalidNetworkError
from app.routing.graph_builder import (
    RoadGraphBuilder,
    build_graph_from_dataset,
    build_road_graph,
)
from app.routing.interfaces import (
    GeoJSONLineString,
    GeoJSONPoint,
    RoadNetworkGraph,
    RoadNode,
    RoadSegment,
)


def _node(nid: str, lon: float, lat: float) -> RoadNode:
    return RoadNode(
        node_id=nid,
        geometry=GeoJSONPoint(coordinates=(lon, lat)),
        name=f"Node {nid}",
    )


def _seg(
    sid: str,
    u: str,
    v: str,
    length_m: float,
    coords: list[tuple[float, float]],
    *,
    bidirectional: bool = True,
) -> RoadSegment:
    return RoadSegment(
        segment_id=sid,
        from_node_id=u,
        to_node_id=v,
        length_m=length_m,
        bidirectional=bidirectional,
        geometry=GeoJSONLineString(coordinates=coords),
    )


def test_dataset_graph_counts_and_protocol() -> None:
    g = build_graph_from_dataset()
    assert isinstance(g, RoadNetworkGraph)
    assert g.node_count == 34
    assert g.physical_segment_count == 48
    assert g.edge_count == 96  # all 48 segments are bidirectional


def test_one_way_and_parallel_roads_preserved() -> None:
    nodes = [_node("A", 85.82, 20.29), _node("B", 85.821, 20.29)]
    segments = [
        _seg("S-1", "A", "B", 100.0, [(85.82, 20.29), (85.821, 20.29)], bidirectional=False),
        _seg("S-2", "A", "B", 140.0, [(85.82, 20.29), (85.8205, 20.2905), (85.821, 20.29)], bidirectional=True),
    ]
    g = build_road_graph(nodes, segments)
    assert g.node_count == 2
    assert g.physical_segment_count == 2
    # S-1 (1 dir) + S-2 (2 dir) = 3 directed edges
    assert g.edge_count == 3
    assert set(g.graph["A"]["B"].keys()) == {"S-1", "S-2"}
    assert set(g.graph["B"]["A"].keys()) == {"S-2"}


def test_invalid_endpoint_and_self_loop_rejected() -> None:
    nodes = [_node("A", 85.82, 20.29)]
    with pytest.raises(InvalidNetworkError, match="unknown end_node_id"):
        build_road_graph(
            nodes,
            [_seg("S-1", "A", "MISSING", 50.0, [(85.82, 20.29), (85.821, 20.29)])],
        )
    with pytest.raises(InvalidNetworkError, match="self-loop"):
        build_road_graph(
            nodes,
            [_seg("S-1", "A", "A", 50.0, [(85.82, 20.29), (85.82, 20.29)])],
        )


def test_source_dataset_not_mutated() -> None:
    data = load_complete_network()
    snapshot = copy.deepcopy(data)
    RoadGraphBuilder().build_from_geojson(data)
    assert data == snapshot
