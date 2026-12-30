"""Topology and referential integrity tests for Anandapur Demo Village."""

from __future__ import annotations

import networkx as nx

from app.routing.data_generation.validation import build_validation_graph
from app.routing.dataset_loader import load_complete_network


def test_unique_ids_and_valid_references() -> None:
    net = load_complete_network()
    node_ids = [f["properties"]["id"] for f in net["nodes"]["features"]]
    road_ids = [f["properties"]["id"] for f in net["roads"]["features"]]
    assert len(node_ids) == len(set(node_ids))
    assert len(road_ids) == len(set(road_ids))

    node_set = set(node_ids)
    for f in net["facilities"]["features"]:
        assert f["properties"]["access_node_id"] in node_set
    for f in net["landmarks"]["features"]:
        assert f["properties"]["node_id"] in node_set
    for f in net["residential_access"]["features"]:
        assert f["properties"]["node_id"] in node_set


def test_baseline_graph_connected_and_clean() -> None:
    net = load_complete_network()
    g = build_validation_graph(net["nodes"], net["roads"])
    assert nx.number_connected_components(g) == 1
    assert list(nx.isolates(g)) == []
    assert list(nx.selfloop_edges(g)) == []
    assert len(nx.cycle_basis(g)) >= 3
    assert len(list(nx.bridges(g))) >= 2


def test_all_facilities_and_residential_reachable_from_entrance() -> None:
    net = load_complete_network()
    g = build_validation_graph(net["nodes"], net["roads"])
    for f in net["facilities"]["features"]:
        assert nx.has_path(g, "N-001", f["properties"]["access_node_id"])
    for f in net["residential_access"]["features"]:
        assert nx.has_path(g, "N-001", f["properties"]["node_id"])
    for f in net["landmarks"]["features"]:
        assert nx.has_path(g, "N-001", f["properties"]["node_id"])
