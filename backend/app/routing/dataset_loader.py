"""Reusable, FastAPI-free loader and validator for GaonReach GIS datasets.

Supports custom ``data_dir`` paths for isolated unit testing and future
Member 2 database import integration. Maintains no global mutable state.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .data_generation.geometry_utils import is_valid_wgs84_coord
from .exceptions import InvalidCoordinateError, InvalidNetworkError, InvalidScenarioError

DEFAULT_DATASETS_DIR = Path(__file__).resolve().parents[3] / "datasets" / "gis"


def _resolve_dir(data_dir: Path | str | None) -> Path:
    return Path(data_dir) if data_dir is not None else DEFAULT_DATASETS_DIR


def _read_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"Dataset file not found: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise InvalidNetworkError(
            f"Invalid JSON in dataset file: {path.name}",
            details={"path": str(path), "error": str(exc)},
        ) from exc
    if not isinstance(data, dict):
        raise InvalidNetworkError(
            f"Expected JSON object in {path.name}",
            details={"path": str(path)},
        )
    return data


def _validate_feature_collection(
    data: dict[str, Any],
    *,
    expected_geom_type: str,
    required_props: tuple[str, ...],
    label: str,
) -> dict[str, Any]:
    if data.get("type") != "FeatureCollection":
        raise InvalidNetworkError(f"{label}: expected GeoJSON FeatureCollection.")
    features = data.get("features")
    if not isinstance(features, list) or len(features) == 0:
        raise InvalidNetworkError(f"{label}: features must be a non-empty list.")

    seen_ids: set[str] = set()
    for idx, feat in enumerate(features):
        if not isinstance(feat, dict) or feat.get("type") != "Feature":
            raise InvalidNetworkError(f"{label}[{idx}]: expected GeoJSON Feature.")
        geom = feat.get("geometry")
        if not isinstance(geom, dict) or geom.get("type") != expected_geom_type:
            raise InvalidNetworkError(
                f"{label}[{idx}]: expected geometry type {expected_geom_type}."
            )
        coords = geom.get("coordinates")
        if expected_geom_type == "Point":
            if not is_valid_wgs84_coord(coords):
                raise InvalidCoordinateError(
                    f"{label}[{idx}]: invalid WGS84 Point coordinates {coords!r}."
                )
        elif expected_geom_type == "LineString":
            if not isinstance(coords, list) or len(coords) < 2:
                raise InvalidNetworkError(
                    f"{label}[{idx}]: LineString must have at least 2 coordinates."
                )
            for pt in coords:
                if not is_valid_wgs84_coord(pt):
                    raise InvalidCoordinateError(
                        f"{label}[{idx}]: invalid WGS84 LineString coordinate {pt!r}."
                    )

        props = feat.get("properties")
        if not isinstance(props, dict):
            raise InvalidNetworkError(f"{label}[{idx}]: properties must be a dict.")
        missing = [key for key in required_props if key not in props]
        if missing:
            raise InvalidNetworkError(
                f"{label}[{idx}]: missing required properties {missing}."
            )
        fid = str(props["id"])
        if fid in seen_ids:
            raise InvalidNetworkError(f"{label}: duplicate feature id {fid}.")
        seen_ids.add(fid)

    return data


def load_village(data_dir: Path | str | None = None) -> dict[str, Any]:
    """Load village metadata from ``synthetic/village.json``."""
    base = _resolve_dir(data_dir)
    data = _read_json(base / "synthetic" / "village.json")
    for key in ("village_id", "name", "crs", "center", "bounding_box"):
        if key not in data:
            raise InvalidNetworkError(f"village.json missing required key '{key}'.")
    return data


def load_nodes(data_dir: Path | str | None = None) -> dict[str, Any]:
    """Load and validate road nodes GeoJSON FeatureCollection."""
    base = _resolve_dir(data_dir)
    data = _read_json(base / "synthetic" / "nodes.geojson")
    return _validate_feature_collection(
        data,
        expected_geom_type="Point",
        required_props=("id", "village_id", "name", "node_type"),
        label="nodes.geojson",
    )


def load_roads(data_dir: Path | str | None = None) -> dict[str, Any]:
    """Load and validate road segments GeoJSON FeatureCollection."""
    base = _resolve_dir(data_dir)
    data = _read_json(base / "synthetic" / "roads.geojson")
    return _validate_feature_collection(
        data,
        expected_geom_type="LineString",
        required_props=(
            "id",
            "village_id",
            "name",
            "start_node_id",
            "end_node_id",
            "length_m",
        ),
        label="roads.geojson",
    )


def load_facilities(data_dir: Path | str | None = None) -> dict[str, Any]:
    """Load and validate essential facilities GeoJSON FeatureCollection."""
    base = _resolve_dir(data_dir)
    data = _read_json(base / "synthetic" / "facilities.geojson")
    return _validate_feature_collection(
        data,
        expected_geom_type="Point",
        required_props=("id", "village_id", "name", "category", "access_node_id"),
        label="facilities.geojson",
    )


def load_landmarks(data_dir: Path | str | None = None) -> dict[str, Any]:
    """Load and validate local landmarks GeoJSON FeatureCollection."""
    base = _resolve_dir(data_dir)
    data = _read_json(base / "synthetic" / "landmarks.geojson")
    return _validate_feature_collection(
        data,
        expected_geom_type="Point",
        required_props=("id", "village_id", "name", "category", "node_id"),
        label="landmarks.geojson",
    )


def load_residential_access(data_dir: Path | str | None = None) -> dict[str, Any]:
    """Load and validate synthetic residential access points FeatureCollection."""
    base = _resolve_dir(data_dir)
    data = _read_json(base / "synthetic" / "residential_access.geojson")
    return _validate_feature_collection(
        data,
        expected_geom_type="Point",
        required_props=("id", "village_id", "name", "node_id", "cluster"),
        label="residential_access.geojson",
    )


def load_observations(data_dir: Path | str | None = None) -> dict[str, Any]:
    """Load baseline road observations JSON."""
    base = _resolve_dir(data_dir)
    data = _read_json(base / "synthetic" / "observations.json")
    obs = data.get("observations")
    if not isinstance(obs, list):
        raise InvalidNetworkError("observations.json: 'observations' must be a list.")
    seen: set[str] = set()
    for item in obs:
        oid = item.get("observation_id")
        if not oid or "segment_id" not in item:
            raise InvalidNetworkError("observations.json: entry missing observation_id or segment_id.")
        if oid in seen:
            raise InvalidNetworkError(f"observations.json: duplicate observation_id {oid}.")
        seen.add(oid)
    return data


def load_scenario(
    scenario_name: str,
    data_dir: Path | str | None = None,
) -> dict[str, Any]:
    """Load a scenario configuration JSON by stem name (e.g., ``heavy_rain``)."""
    base = _resolve_dir(data_dir)
    stem = scenario_name[:-5] if scenario_name.endswith(".json") else scenario_name
    path = base / "scenarios" / f"{stem}.json"
    if not path.is_file():
        raise InvalidScenarioError(
            f"Scenario file not found: {stem}.json",
            details={"scenario": stem, "path": str(path)},
        )
    data = _read_json(path)
    for key in ("scenario_id", "name", "is_simulation", "affected_segments"):
        if key not in data:
            raise InvalidScenarioError(
                f"Scenario '{stem}' missing required key '{key}'."
            )
    return data


def load_complete_network(data_dir: Path | str | None = None) -> dict[str, Any]:
    """Load all village datasets and validate cross-dataset referential integrity."""
    base = _resolve_dir(data_dir)
    village = load_village(base)
    nodes = load_nodes(base)
    roads = load_roads(base)
    facilities = load_facilities(base)
    landmarks = load_landmarks(base)
    residential = load_residential_access(base)
    observations = load_observations(base)

    node_ids = {f["properties"]["id"] for f in nodes["features"]}
    road_ids = {f["properties"]["id"] for f in roads["features"]}

    for feat in roads["features"]:
        props = feat["properties"]
        if props["start_node_id"] not in node_ids or props["end_node_id"] not in node_ids:
            raise InvalidNetworkError(
                f"Road {props['id']} references missing node endpoint."
            )

    for label, fc, ref_key in (
        ("facility", facilities, "access_node_id"),
        ("landmark", landmarks, "node_id"),
        ("residential", residential, "node_id"),
    ):
        for feat in fc["features"]:
            nid = feat["properties"][ref_key]
            if nid not in node_ids:
                raise InvalidNetworkError(
                    f"{label} {feat['properties']['id']} references missing node {nid}."
                )

    for obs in observations["observations"]:
        sid = obs["segment_id"]
        if sid not in road_ids:
            raise InvalidNetworkError(
                f"Observation {obs['observation_id']} references missing road {sid}."
            )

    return {
        "village": village,
        "nodes": nodes,
        "roads": roads,
        "facilities": facilities,
        "landmarks": landmarks,
        "residential_access": residential,
        "observations": observations,
    }
