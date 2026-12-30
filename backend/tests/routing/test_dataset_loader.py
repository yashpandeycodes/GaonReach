"""Tests for backend/app/routing/dataset_loader.py."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.routing.dataset_loader import (
    load_complete_network,
    load_facilities,
    load_landmarks,
    load_nodes,
    load_observations,
    load_residential_access,
    load_roads,
    load_scenario,
    load_village,
)
from app.routing.exceptions import (
    InvalidCoordinateError,
    InvalidNetworkError,
    InvalidScenarioError,
)


def test_load_complete_network_succeeds() -> None:
    net = load_complete_network()
    assert net["village"]["village_id"] == "V-001"
    assert len(net["nodes"]["features"]) == 34
    assert len(net["roads"]["features"]) == 48
    assert len(net["facilities"]["features"]) == 8
    assert len(net["landmarks"]["features"]) == 10
    assert len(net["residential_access"]["features"]) == 12
    assert len(net["observations"]["observations"]) >= 8


def test_individual_loaders_succeed() -> None:
    assert load_village()["is_synthetic"] is True
    assert load_nodes()["type"] == "FeatureCollection"
    assert load_roads()["type"] == "FeatureCollection"
    assert load_facilities()["type"] == "FeatureCollection"
    assert load_landmarks()["type"] == "FeatureCollection"
    assert load_residential_access()["type"] == "FeatureCollection"
    assert load_observations()["is_synthetic"] is True
    assert load_scenario("heavy_rain")["scenario_id"] == "SC-002"
    assert load_scenario("normal.json")["scenario_id"] == "SC-001"


def test_missing_file_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_nodes(tmp_path)


def test_missing_scenario_raises(tmp_path: Path) -> None:
    with pytest.raises(InvalidScenarioError):
        load_scenario("does_not_exist", tmp_path)


def test_invalid_json_raises(tmp_path: Path) -> None:
    syn = tmp_path / "synthetic"
    syn.mkdir(parents=True)
    (syn / "nodes.geojson").write_text("{bad json", encoding="utf-8")
    with pytest.raises(InvalidNetworkError, match="Invalid JSON"):
        load_nodes(tmp_path)


def test_invalid_geojson_type_raises(tmp_path: Path) -> None:
    syn = tmp_path / "synthetic"
    syn.mkdir(parents=True)
    (syn / "nodes.geojson").write_text(
        json.dumps({"type": "Feature", "features": []}), encoding="utf-8"
    )
    with pytest.raises(InvalidNetworkError, match="FeatureCollection"):
        load_nodes(tmp_path)


def test_invalid_coordinate_bounds_raises(tmp_path: Path) -> None:
    syn = tmp_path / "synthetic"
    syn.mkdir(parents=True)
    payload = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [200.0, 20.0]},
                "properties": {
                    "id": "N-001",
                    "village_id": "V-001",
                    "name": "Bad Node",
                    "node_type": "junction",
                },
            }
        ],
    }
    (syn / "nodes.geojson").write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(InvalidCoordinateError):
        load_nodes(tmp_path)


def test_duplicate_node_ids_raise(tmp_path: Path) -> None:
    syn = tmp_path / "synthetic"
    syn.mkdir(parents=True)
    feat = {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [85.82, 20.29]},
        "properties": {
            "id": "N-001",
            "village_id": "V-001",
            "name": "Dup",
            "node_type": "junction",
        },
    }
    (syn / "nodes.geojson").write_text(
        json.dumps({"type": "FeatureCollection", "features": [feat, feat]}),
        encoding="utf-8",
    )
    with pytest.raises(InvalidNetworkError, match="duplicate"):
        load_nodes(tmp_path)
