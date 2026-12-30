"""Geometry validation tests for Anandapur Demo Village (V-001)."""

from __future__ import annotations

from app.routing.data_generation.geometry_utils import (
    compute_linestring_length_m,
    find_unintended_crossings,
    is_valid_wgs84_coord,
    is_within_demo_region,
)
from app.routing.dataset_loader import load_complete_network


def test_all_node_coordinates_valid_and_in_region() -> None:
    net = load_complete_network()
    for feat in net["nodes"]["features"]:
        coord = feat["geometry"]["coordinates"]
        assert is_valid_wgs84_coord(coord)
        assert is_within_demo_region(coord)


def test_road_endpoints_match_referenced_nodes() -> None:
    net = load_complete_network()
    nmap = {
        f["properties"]["id"]: tuple(f["geometry"]["coordinates"])
        for f in net["nodes"]["features"]
    }
    for feat in net["roads"]["features"]:
        props = feat["properties"]
        coords = feat["geometry"]["coordinates"]
        assert len(coords) >= 2
        assert tuple(coords[0]) == nmap[props["start_node_id"]]
        assert tuple(coords[-1]) == nmap[props["end_node_id"]]


def test_road_geodesic_lengths_and_widths_positive() -> None:
    net = load_complete_network()
    for feat in net["roads"]["features"]:
        props = feat["properties"]
        coords = feat["geometry"]["coordinates"]
        recomputed = compute_linestring_length_m(coords)
        assert props["length_m"] > 0
        assert abs(props["length_m"] - recomputed) <= 0.05
        if props["width_m"] is not None:
            assert props["width_m"] > 0


def test_no_unintended_road_crossings() -> None:
    net = load_complete_network()
    crossings = find_unintended_crossings(net["roads"]["features"])
    assert crossings == []
