"""Geodesic geometry helpers using PyProj (WGS84) and Shapely."""

from __future__ import annotations

import math
from typing import Any, Sequence

from pyproj import Geod
from shapely.geometry import LineString

WGS84_GEOD = Geod(ellps="WGS84")

# Approximate bounding box covering the fictional Odisha demonstration region.
DEMO_REGION_BOUNDS: dict[str, float] = {
    "min_lon": 85.75,
    "max_lon": 85.90,
    "min_lat": 20.22,
    "max_lat": 20.36,
}


def is_valid_wgs84_coord(coord: Sequence[Any]) -> bool:
    """Return True if coord is a finite [longitude, latitude] pair in WGS84 bounds."""
    if not isinstance(coord, (list, tuple)) or len(coord) < 2:
        return False
    lon, lat = coord[0], coord[1]
    if not isinstance(lon, (int, float)) or not isinstance(lat, (int, float)):
        return False
    if isinstance(lon, bool) or isinstance(lat, bool):
        return False
    if not (math.isfinite(lon) and math.isfinite(lat)):
        return False
    return -180.0 <= float(lon) <= 180.0 and -90.0 <= float(lat) <= 90.0


def is_within_demo_region(coord: Sequence[float]) -> bool:
    """Return True if a valid WGS84 [lon, lat] pair lies within the demo area."""
    if not is_valid_wgs84_coord(coord):
        return False
    lon, lat = float(coord[0]), float(coord[1])
    return (
        DEMO_REGION_BOUNDS["min_lon"] <= lon <= DEMO_REGION_BOUNDS["max_lon"]
        and DEMO_REGION_BOUNDS["min_lat"] <= lat <= DEMO_REGION_BOUNDS["max_lat"]
    )


def compute_geodesic_distance_m(
    coord_a: Sequence[float],
    coord_b: Sequence[float],
) -> float:
    """Compute WGS84 geodesic distance in metres between two [lon, lat] points."""
    if not is_valid_wgs84_coord(coord_a) or not is_valid_wgs84_coord(coord_b):
        raise ValueError(f"Invalid WGS84 coordinates: {coord_a!r}, {coord_b!r}")
    _, _, dist_m = WGS84_GEOD.inv(
        float(coord_a[0]),
        float(coord_a[1]),
        float(coord_b[0]),
        float(coord_b[1]),
    )
    return float(dist_m)


def compute_linestring_length_m(coordinates: Sequence[Sequence[float]]) -> float:
    """Compute total WGS84 geodesic length in metres for a LineString."""
    if len(coordinates) < 2:
        raise ValueError("LineString must contain at least 2 coordinate pairs.")
    total_m = 0.0
    for start, end in zip(coordinates[:-1], coordinates[1:]):
        total_m += compute_geodesic_distance_m(start, end)
    return round(total_m, 2)


def compute_bounding_box(features: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """Compute min/max WGS84 bounding box and centre across GeoJSON features."""
    lons: list[float] = []
    lats: list[float] = []

    for feature in features:
        geom = feature.get("geometry", {})
        gtype = geom.get("type")
        coords = geom.get("coordinates", [])
        if gtype == "Point" and is_valid_wgs84_coord(coords):
            lons.append(float(coords[0]))
            lats.append(float(coords[1]))
        elif gtype == "LineString":
            for pt in coords:
                if is_valid_wgs84_coord(pt):
                    lons.append(float(pt[0]))
                    lats.append(float(pt[1]))

    if not lons or not lats:
        raise ValueError("Cannot compute bounding box from empty feature set.")

    min_lon, max_lon = min(lons), max(lons)
    min_lat, max_lat = min(lats), max(lats)
    return {
        "bbox": [round(min_lon, 6), round(min_lat, 6), round(max_lon, 6), round(max_lat, 6)],
        "min_lon": round(min_lon, 6),
        "min_lat": round(min_lat, 6),
        "max_lon": round(max_lon, 6),
        "max_lat": round(max_lat, 6),
        "center": [
            round((min_lon + max_lon) / 2.0, 6),
            round((min_lat + max_lat) / 2.0, 6),
        ],
    }


def find_unintended_crossings(
    road_features: Sequence[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Detect road LineStrings that cross/overlap without sharing a declared node.

    Shared start/end node endpoints are permitted; any other interior intersection
    is reported as an unintended crossing requiring a junction node or rerouting.
    """
    crossings: list[dict[str, Any]] = []
    lines: list[tuple[str, set[str], LineString]] = []

    for feat in road_features:
        props = feat.get("properties", {})
        seg_id = str(props.get("id", ""))
        endpoints = {str(props.get("start_node_id", "")), str(props.get("end_node_id", ""))}
        coords = feat.get("geometry", {}).get("coordinates", [])
        if len(coords) >= 2:
            lines.append((seg_id, endpoints, LineString(coords)))

    for i in range(len(lines)):
        id_a, ep_a, line_a = lines[i]
        for j in range(i + 1, len(lines)):
            id_b, ep_b, line_b = lines[j]
            if not line_a.intersects(line_b):
                continue
            inter = line_a.intersection(line_b)
            # If the two segments share a declared endpoint and meet only at a Point, allow it.
            if ep_a & ep_b and inter.geom_type == "Point":
                continue
            crossings.append(
                {
                    "segment_a": id_a,
                    "segment_b": id_b,
                    "intersection_type": inter.geom_type,
                }
            )
    return crossings
