"""Structural validation and physical infrastructure statistics for road graphs.

Distinguishes structural data errors (invalid coordinates, dangling references,
non-positive weights, bad geometry endpoints) from legitimate disconnected
network scenarios (e.g., isolated nodes or multiple components).
"""

from __future__ import annotations

import math
import statistics
from typing import Any

import networkx as nx

from .data_generation.geometry_utils import compute_geodesic_distance_m, is_valid_wgs84_coord
from .graph_builder import VillageRoadGraph


def _is_close_coord(
    a: list[float] | tuple[float, float],
    b: list[float] | tuple[float, float],
    tol_m: float = 0.5,
) -> bool:
    return compute_geodesic_distance_m(a, b) <= tol_m


def compute_graph_statistics(road_graph: VillageRoadGraph) -> dict[str, Any]:
    """Compute accurate physical & directed graph statistics without double-counting."""
    g = road_graph.graph
    physical_segments = road_graph.get_physical_segments()
    lengths = [float(s["length_m"]) for s in physical_segments]
    one_way_count = sum(1 for s in physical_segments if not s.get("is_bidirectional", True))
    bidirectional_count = len(physical_segments) - one_way_count

    undirected = g.to_undirected(as_view=True)
    component_count = nx.number_connected_components(undirected) if g.number_of_nodes() > 0 else 0
    density = round(nx.density(g), 6) if g.number_of_nodes() > 1 else 0.0

    return {
        "total_unique_nodes": g.number_of_nodes(),
        "total_physical_segments": len(physical_segments),
        "total_directed_edges": g.number_of_edges(),
        "total_physical_length_m": round(sum(lengths), 2),
        "average_segment_length_m": round(statistics.mean(lengths), 2) if lengths else 0.0,
        "connected_component_count": component_count,
        "graph_density": density,
        "one_way_road_count": one_way_count,
        "bidirectional_road_count": bidirectional_count,
    }


def validate_road_graph(
    road_graph: VillageRoadGraph,
    *,
    endpoint_tolerance_m: float = 0.5,
) -> dict[str, Any]:
    """Validate structural integrity of a ``VillageRoadGraph``.

    Returns a dictionary containing:
    - ``valid``: True when zero structural errors exist (disconnected graphs are
      reported as warnings, NOT structural errors).
    - ``errors``: hard structural defects.
    - ``warnings``: missing optional attributes, isolated nodes, multiple components.
    - ``statistics``: computed physical and directed graph counts.
    """
    g = road_graph.graph
    errors: list[str] = []
    warnings: list[str] = []

    if g.number_of_nodes() == 0:
        warnings.append("Graph contains zero nodes.")

    node_coords: dict[str, tuple[float, float]] = {}
    for nid, attrs in g.nodes(data=True):
        lon = attrs.get("lon")
        lat = attrs.get("lat")
        if lon is None or lat is None or not is_valid_wgs84_coord((lon, lat)):
            errors.append(f"Node {nid}: missing or invalid WGS84 coordinates.")
        else:
            node_coords[nid] = (float(lon), float(lat))

    seen_physical: set[str] = set()
    for u, v, key, data in g.edges(keys=True, data=True):
        seg_id = str(data.get("segment_id", key))
        if u not in node_coords or v not in node_coords:
            errors.append(f"Edge {seg_id} ({u}->{v}): dangling node reference.")
        if u == v:
            errors.append(f"Edge {seg_id}: self-loop on node {u}.")

        length_m = data.get("length_m")
        if length_m is None or not isinstance(length_m, (int, float)) or not math.isfinite(length_m) or length_m <= 0:
            errors.append(f"Edge {seg_id}: invalid length_m ({length_m!r}).")

        coords = data.get("geometry_coords")
        if not isinstance(coords, list) or len(coords) < 2:
            errors.append(f"Edge {seg_id}: malformed LineString geometry.")
        else:
            for pt in coords:
                if not is_valid_wgs84_coord(pt):
                    errors.append(f"Edge {seg_id}: invalid geometry coordinate {pt!r}.")
            if u in node_coords and not _is_close_coord(coords[0], node_coords[u], endpoint_tolerance_m):
                errors.append(
                    f"Edge {seg_id}: geometry start {coords[0]} does not match node {u} {node_coords[u]}."
                )
            if v in node_coords and not _is_close_coord(coords[-1], node_coords[v], endpoint_tolerance_m):
                errors.append(
                    f"Edge {seg_id}: geometry end {coords[-1]} does not match node {v} {node_coords[v]}."
                )

        if not data.get("is_reverse", False):
            if seg_id in seen_physical:
                errors.append(f"Duplicate forward physical segment record: {seg_id}.")
            seen_physical.add(seg_id)

            if data.get("width_m") is None:
                warnings.append(f"Segment {seg_id}: missing width_m.")
            if data.get("surface") is None:
                warnings.append(f"Segment {seg_id}: missing surface.")

    if g.number_of_nodes() > 0:
        undirected = g.to_undirected(as_view=True)
        isolated = sorted(nx.isolates(undirected))
        if isolated:
            warnings.append(f"Isolated nodes present: {isolated}.")
        comp_count = nx.number_connected_components(undirected)
        if comp_count > 1:
            warnings.append(
                f"Network is disconnected ({comp_count} connected components)."
            )

    stats = compute_graph_statistics(road_graph)
    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "statistics": stats,
    }
