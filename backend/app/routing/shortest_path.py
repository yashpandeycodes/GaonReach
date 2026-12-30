"""Shortest-distance routing using Dijkstra and A* on ``VillageRoadGraph``.

Features:
- Optimizes ``sum(segment.length_m)`` using NetworkX ``MultiDiGraph`` edges.
- Supports ``algorithm="dijkstra"`` and ``algorithm="astar"``.
- A* uses a conservative geodesic lower-bound heuristic (scaled by ``0.999``
  to remain strictly admissible under rounding in stored ``length_m`` values).
- Preserves exact parallel edge selection via ``(u, v, key)`` where ``key`` is
  the physical ``segment_id`` and applies deterministic tie-breaking.
- Temporary segment exclusion uses non-destructive ``nx.subgraph_view`` so
  the baseline graph is never mutated and concurrent requests stay isolated.
"""

from __future__ import annotations

import copy
import heapq
import math
from typing import Any, Collection, Literal

import networkx as nx

from .data_generation.geometry_utils import compute_geodesic_distance_m
from .exceptions import InvalidNetworkError, RoadSegmentNotFoundError, RoutingError
from .graph_builder import VillageRoadGraph
from .route_geometry import build_route_geometry
from .route_metrics import compute_route_metrics

SUPPORTED_ALGORITHMS = frozenset({"dijkstra", "astar"})
# Conservative factor so stored rounding of length_m (0.01 m) never breaks admissibility.
HEURISTIC_SAFETY_SCALE = 0.999


def _validate_algorithm(algorithm: str) -> Literal["dijkstra", "astar"]:
    normalized = algorithm.strip().lower()
    if normalized not in SUPPORTED_ALGORITHMS:
        raise RoutingError(
            f"Unsupported routing algorithm '{algorithm}'. Choose from: {sorted(SUPPORTED_ALGORITHMS)}.",
            code="invalid_algorithm",
            details={"algorithm": algorithm},
        )
    return normalized  # type: ignore[return-value]


def _validate_exclusions(
    road_graph: VillageRoadGraph,
    excluded_segment_ids: Collection[str] | None,
) -> frozenset[str]:
    if not excluded_segment_ids:
        return frozenset()
    excluded: set[str] = set()
    unknown: list[str] = []
    for seg_id in excluded_segment_ids:
        sid = str(seg_id)
        if not road_graph.has_segment(sid):
            unknown.append(sid)
        else:
            excluded.add(sid)
    if unknown:
        raise RoadSegmentNotFoundError(
            f"Unknown excluded road segment ID(s): {sorted(unknown)}.",
            details={"unknown_segment_ids": sorted(unknown)},
        )
    return frozenset(excluded)


def _filtered_view(
    road_graph: VillageRoadGraph,
    excluded: frozenset[str],
) -> nx.MultiDiGraph:
    if not excluded:
        return road_graph.graph
    return nx.subgraph_view(
        road_graph.graph,
        filter_edge=lambda u, v, k: k not in excluded,
    )


def _geodesic_heuristic(
    graph: nx.MultiDiGraph,
    node_id: str,
    target_id: str,
) -> float:
    """Admissible WGS84 geodesic lower-bound distance in metres."""
    n = graph.nodes[node_id]
    t = graph.nodes[target_id]
    if (
        n.get("lon") is None
        or n.get("lat") is None
        or t.get("lon") is None
        or t.get("lat") is None
    ):
        return 0.0
    return (
        compute_geodesic_distance_m(
            (float(n["lon"]), float(n["lat"])),
            (float(t["lon"]), float(t["lat"])),
        )
        * HEURISTIC_SAFETY_SCALE
    )


def _search_multidigraph(
    graph: nx.MultiDiGraph,
    origin_node_id: str,
    destination_node_id: str,
    algorithm: Literal["dijkstra", "astar"],
    *,
    weight_attr: str = "length_m",
    heuristic_scale: float = HEURISTIC_SAFETY_SCALE,
) -> list[tuple[str, str, str]] | None:
    """Deterministic Dijkstra or A* over a MultiDiGraph returning exact (u, v, key) edges."""
    counter = 0
    h0 = (
        _geodesic_heuristic(graph, origin_node_id, destination_node_id)
        * (heuristic_scale / HEURISTIC_SAFETY_SCALE)
        if algorithm == "astar" and heuristic_scale > 0.0
        else 0.0
    )
    # Heap tuple: (f_score, g_score, node_id, counter)
    heap: list[tuple[float, float, str, int]] = [(h0, 0.0, origin_node_id, counter)]
    best_g: dict[str, float] = {origin_node_id: 0.0}
    came_from: dict[str, tuple[str, str, str]] = {}
    closed: set[str] = set()

    while heap:
        _f, g_curr, u, _ = heapq.heappop(heap)
        if u in closed:
            continue
        if u == destination_node_id:
            edges: list[tuple[str, str, str]] = []
            curr = destination_node_id
            while curr != origin_node_id:
                prev_u, prev_v, prev_key = came_from[curr]
                edges.append((prev_u, prev_v, prev_key))
                curr = prev_u
            edges.reverse()
            return edges
        closed.add(u)

        # Deterministic neighbor and parallel-edge ordering
        outgoing: list[tuple[str, str, dict[str, Any]]] = []
        for v, key_map in graph.adj[u].items():
            for key, data in key_map.items():
                outgoing.append((str(v), str(key), data))
        outgoing.sort(key=lambda item: (item[0], item[1]))

        for v, key, data in outgoing:
            if v in closed:
                continue
            weight = data.get(weight_attr)
            if weight is None or not math.isfinite(float(weight)) or float(weight) <= 0.0:
                raise InvalidNetworkError(
                    f"Edge {key} ({u}->{v}) has invalid non-positive weight {weight!r} for '{weight_attr}'."
                )
            tentative_g = g_curr + float(weight)
            prev_best = best_g.get(v, math.inf)
            if tentative_g < prev_best:
                best_g[v] = tentative_g
                came_from[v] = (u, v, key)
                h_val = (
                    _geodesic_heuristic(graph, v, destination_node_id)
                    * (heuristic_scale / HEURISTIC_SAFETY_SCALE)
                    if algorithm == "astar" and heuristic_scale > 0.0
                    else 0.0
                )
                counter += 1
                heapq.heappush(heap, (tentative_g + h_val, tentative_g, v, counter))

    return None


def calculate_shortest_path(
    road_graph: VillageRoadGraph,
    origin_node_id: str,
    destination_node_id: str,
    *,
    algorithm: str = "dijkstra",
    excluded_segment_ids: Collection[str] | None = None,
) -> dict[str, Any]:
    """Compute a distance-only shortest path between two graph node IDs.

    Returns a JSON-serialisable dictionary with ``status`` in:
    - ``"route_found"``: continuous route with valid GeoJSON ``LineString``.
    - ``"same_location"``: explicit zero-distance result (no 1-coord LineString).
    - ``"no_route"``: disconnected or blocked destination (no fabricated geometry).
    """
    algo = _validate_algorithm(algorithm)
    if road_graph.node_count == 0:
        raise InvalidNetworkError("Cannot compute route on an empty road network.")

    if origin_node_id not in road_graph.graph:
        raise RoutingError(
            f"Origin node '{origin_node_id}' does not exist in the road network.",
            code="node_not_found",
            details={"node_id": origin_node_id, "role": "origin"},
        )
    if destination_node_id not in road_graph.graph:
        raise RoutingError(
            f"Destination node '{destination_node_id}' does not exist in the road network.",
            code="node_not_found",
            details={"node_id": destination_node_id, "role": "destination"},
        )

    excluded = _validate_exclusions(road_graph, excluded_segment_ids)

    if origin_node_id == destination_node_id:
        node = road_graph.graph.nodes[origin_node_id]
        return {
            "status": "same_location",
            "origin_node_id": origin_node_id,
            "destination_node_id": destination_node_id,
            "node_ids": [origin_node_id],
            "segment_ids": [],
            "directed_edges": [],
            "total_distance_m": 0.0,
            "total_distance_km": 0.0,
            "routing_cost": 0.0,
            "segment_count": 0,
            "geometry": None,
            "point_coordinates": [float(node["lon"]), float(node["lat"])],
            "algorithm": algo,
            "excluded_segment_ids": sorted(excluded),
            "metrics": compute_route_metrics([]),
            "explanation": (
                f"Origin and destination are both node {origin_node_id}; zero distance."
            ),
            "provenance": road_graph.provenance,
            "is_vehicle_aware": False,
        }

    view = _filtered_view(road_graph, excluded)
    edge_path = _search_multidigraph(view, origin_node_id, destination_node_id, algo)

    if edge_path is None:
        return {
            "status": "no_route",
            "origin_node_id": origin_node_id,
            "destination_node_id": destination_node_id,
            "node_ids": [],
            "segment_ids": [],
            "directed_edges": [],
            "total_distance_m": None,
            "total_distance_km": None,
            "routing_cost": None,
            "segment_count": 0,
            "geometry": None,
            "algorithm": algo,
            "excluded_segment_ids": sorted(excluded),
            "explanation": (
                f"No continuous road route exists from {origin_node_id} to "
                f"{destination_node_id}"
                + (
                    f" with excluded segments {sorted(excluded)}."
                    if excluded
                    else " in the current network."
                )
            ),
            "provenance": road_graph.provenance,
            "is_vehicle_aware": False,
        }

    ordered_nodes = [origin_node_id] + [v for _u, v, _k in edge_path]
    ordered_segments = [k for _u, _v, k in edge_path]
    directed_edge_data = [
        copy.deepcopy(view.edges[u, v, k]) for u, v, k in edge_path
    ]
    directed_edge_summary = [
        {
            "from_node_id": u,
            "to_node_id": v,
            "segment_id": k,
            "name": data.get("name", k),
            "length_m": float(data["length_m"]),
            "is_reverse": bool(data.get("is_reverse", False)),
        }
        for (u, v, k), data in zip(edge_path, directed_edge_data)
    ]

    geometry = build_route_geometry(directed_edge_data)
    metrics = compute_route_metrics(directed_edge_data)

    return {
        "status": "route_found",
        "origin_node_id": origin_node_id,
        "destination_node_id": destination_node_id,
        "node_ids": ordered_nodes,
        "segment_ids": ordered_segments,
        "directed_edges": directed_edge_summary,
        "total_distance_m": metrics["total_distance_m"],
        "total_distance_km": metrics["total_distance_km"],
        "routing_cost": metrics["routing_cost"],
        "segment_count": metrics["segment_count"],
        "geometry": geometry,
        "algorithm": algo,
        "excluded_segment_ids": sorted(excluded),
        "metrics": metrics,
        "explanation": (
            f"Shortest-distance path computed with {algo.upper()} "
            f"({metrics['total_distance_m']:.2f} m across {metrics['segment_count']} segments). "
            "Distance-only reference route; vehicle suitability not yet applied."
        ),
        "provenance": road_graph.provenance,
        "is_vehicle_aware": False,
    }
