"""Spatial location matching (nearest node, nearest segment, snapping).

Uses PyProj local projection (dynamic azimuthal equidistant centred on the
input coordinate) with Shapely ``LineString`` projection so intermediate
vertices and curved segments are matched accurately in metres.

Note on distance semantics:
- ``nearest_node_distance_m`` is the geodesic distance to the closest graph
  junction/node.
- ``nearest_segment_distance_m`` is the perpendicular/clamped distance to the
  closest point anywhere along a complete road ``LineString``.
"""

from __future__ import annotations

import math
from typing import Any, Sequence

from pyproj import CRS, Transformer
from shapely.geometry import LineString, Point

from .data_generation.geometry_utils import compute_geodesic_distance_m, is_valid_wgs84_coord
from .exceptions import InvalidCoordinateError, InvalidNetworkError
from .graph_builder import VillageRoadGraph

DEFAULT_MAX_SNAP_DISTANCE_M = 350.0


def _validate_point(coord: Sequence[float]) -> tuple[float, float]:
    if not is_valid_wgs84_coord(coord):
        raise InvalidCoordinateError(
            f"Invalid WGS84 [longitude, latitude] coordinate: {coord!r}."
        )
    return (float(coord[0]), float(coord[1]))


def _make_local_projector(center_lon: float, center_lat: float) -> tuple[Transformer, Transformer]:
    """Create WGS84 <-> local metric azimuthal equidistant transformers."""
    local_crs = CRS.from_proj4(
        f"+proj=aeqd +lat_0={center_lat} +lon_0={center_lon} +datum=WGS84 +units=m +no_defs"
    )
    to_local = Transformer.from_crs("EPSG:4326", local_crs, always_xy=True)
    to_wgs84 = Transformer.from_crs(local_crs, "EPSG:4326", always_xy=True)
    return to_local, to_wgs84


def find_nearest_node(
    road_graph: VillageRoadGraph,
    coordinates: Sequence[float],
    *,
    max_distance_m: float | None = DEFAULT_MAX_SNAP_DISTANCE_M,
) -> dict[str, Any]:
    """Find the closest graph node to a WGS84 ``[longitude, latitude]`` point."""
    lon, lat = _validate_point(coordinates)
    if road_graph.node_count == 0:
        raise InvalidNetworkError("Cannot match location on an empty road network.")

    best_node_id: str | None = None
    best_coords: tuple[float, float] | None = None
    best_dist = math.inf

    for nid, attrs in road_graph.graph.nodes(data=True):
        n_lon = attrs.get("lon")
        n_lat = attrs.get("lat")
        if n_lon is None or n_lat is None:
            continue
        dist_m = compute_geodesic_distance_m((lon, lat), (float(n_lon), float(n_lat)))
        if dist_m < best_dist or (
            dist_m == best_dist and (best_node_id is None or str(nid) < best_node_id)
        ):
            best_dist = dist_m
            best_node_id = str(nid)
            best_coords = (float(n_lon), float(n_lat))

    if best_node_id is None or best_coords is None:
        raise InvalidNetworkError("Road network contains no nodes with valid coordinates.")

    if max_distance_m is not None and best_dist > max_distance_m:
        raise InvalidCoordinateError(
            f"Location is {best_dist:.1f} m from nearest node {best_node_id}, "
            f"exceeding max_distance_m={max_distance_m:.1f} m.",
            details={
                "input_coordinates": [lon, lat],
                "nearest_node_id": best_node_id,
                "nearest_node_distance_m": round(best_dist, 2),
                "max_distance_m": max_distance_m,
            },
        )

    return {
        "input_coordinates": [lon, lat],
        "node_id": best_node_id,
        "node_coordinates": [best_coords[0], best_coords[1]],
        "distance_m": round(best_dist, 2),
    }


def find_nearest_segment(
    road_graph: VillageRoadGraph,
    coordinates: Sequence[float],
    *,
    max_distance_m: float | None = DEFAULT_MAX_SNAP_DISTANCE_M,
) -> dict[str, Any]:
    """Snap a WGS84 ``[lon, lat]`` point onto the closest complete road LineString."""
    lon, lat = _validate_point(coordinates)
    segments = road_graph.get_physical_segments()
    if not segments:
        raise InvalidNetworkError("Cannot match segment on a road network with no segments.")

    to_local, to_wgs84 = _make_local_projector(lon, lat)
    pt_local = Point(0.0, 0.0)

    best_seg: dict[str, Any] | None = None
    best_dist = math.inf
    best_snapped_local: Point | None = None
    best_fraction = 0.0

    for seg in segments:
        raw_coords = seg.get("geometry_coords")
        if not isinstance(raw_coords, list) or len(raw_coords) < 2:
            continue
        xs = [float(c[0]) for c in raw_coords]
        ys = [float(c[1]) for c in raw_coords]
        lx, ly = to_local.transform(xs, ys)
        line_local = LineString(list(zip(lx, ly)))
        proj_dist = line_local.project(pt_local)
        snapped_local = line_local.interpolate(proj_dist)
        dist_m = float(pt_local.distance(snapped_local))
        seg_id = str(seg["segment_id"])

        if dist_m < best_dist or (
            dist_m == best_dist and best_seg is not None and seg_id < str(best_seg["segment_id"])
        ):
            best_dist = dist_m
            best_seg = seg
            best_snapped_local = snapped_local
            best_fraction = (
                float(proj_dist / line_local.length) if line_local.length > 0 else 0.0
            )

    if best_seg is None or best_snapped_local is None:
        raise InvalidNetworkError("Road network contains no segments with valid geometry.")

    s_lon, s_lat = to_wgs84.transform(best_snapped_local.x, best_snapped_local.y)
    # Use geodesic distance to report consistent metres
    geodesic_dist = compute_geodesic_distance_m((lon, lat), (s_lon, s_lat))

    if max_distance_m is not None and geodesic_dist > max_distance_m:
        raise InvalidCoordinateError(
            f"Location is {geodesic_dist:.1f} m from nearest road segment "
            f"{best_seg['segment_id']}, exceeding max_distance_m={max_distance_m:.1f} m.",
            details={
                "input_coordinates": [lon, lat],
                "nearest_segment_id": best_seg["segment_id"],
                "snap_distance_m": round(geodesic_dist, 2),
                "max_distance_m": max_distance_m,
            },
        )

    # Determine closest endpoint node on the matched segment
    u = str(best_seg["start_node_id"])
    v = str(best_seg["end_node_id"])
    u_attrs = road_graph.graph.nodes[u]
    v_attrs = road_graph.graph.nodes[v]
    d_u = compute_geodesic_distance_m((s_lon, s_lat), (u_attrs["lon"], u_attrs["lat"]))
    d_v = compute_geodesic_distance_m((s_lon, s_lat), (v_attrs["lon"], v_attrs["lat"]))
    closest_node_id = u if d_u <= d_v else v

    return {
        "input_coordinates": [lon, lat],
        "segment_id": str(best_seg["segment_id"]),
        "snapped_coordinates": [round(float(s_lon), 6), round(float(s_lat), 6)],
        "snap_distance_m": round(geodesic_dist, 2),
        "fraction_along_segment": round(max(0.0, min(1.0, best_fraction)), 4),
        "closest_segment_node_id": closest_node_id,
    }


def snap_location_to_network(
    road_graph: VillageRoadGraph,
    coordinates: Sequence[float],
    *,
    max_distance_m: float = DEFAULT_MAX_SNAP_DISTANCE_M,
) -> dict[str, Any]:
    """Combined nearest-node and nearest-segment snap result for a WGS84 point."""
    node_match = find_nearest_node(
        road_graph, coordinates, max_distance_m=max_distance_m
    )
    seg_match = find_nearest_segment(
        road_graph, coordinates, max_distance_m=max_distance_m
    )
    return {
        "input_coordinates": node_match["input_coordinates"],
        "nearest_node_id": node_match["node_id"],
        "nearest_node_distance_m": node_match["distance_m"],
        "nearest_segment_id": seg_match["segment_id"],
        "snapped_coordinates": seg_match["snapped_coordinates"],
        "snap_distance_m": seg_match["snap_distance_m"],
        "fraction_along_segment": seg_match["fraction_along_segment"],
    }
