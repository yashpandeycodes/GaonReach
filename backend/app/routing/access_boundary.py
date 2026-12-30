"""Reachability boundary detection between accessible and blocked regions.

Uses forward directed reachability from ``origin_node_id`` on the vehicle-eligible
graph AND reverse directed reachability from ``destination_node_id`` on the baseline
reference graph so unrelated excluded segments elsewhere in the village are
filtered out.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Collection, Mapping, Sequence

import networkx as nx

from .alternatives import _build_filtered_cost_graph
from .constants import VehicleCategory
from .exceptions import InvalidNetworkError, RoutingError
from .graph_builder import VillageRoadGraph
from .interfaces import VehicleSuitabilityAssessment
from .routing_policy import CostWeightsConfig, RoutingPolicy, parse_routing_policy
from .vehicle_profiles import (
    VehicleProfile,
    load_vehicle_profiles,
    parse_vehicle_category,
)
from .vehicle_routing import _normalize_scenario_overrides


def detect_access_boundary(
    road_graph: VillageRoadGraph,
    origin_node_id: str,
    destination_node_id: str,
    *,
    vehicle: VehicleCategory | str = VehicleCategory.AMBULANCE,
    assessments: Sequence[VehicleSuitabilityAssessment | Mapping[str, Any]] | None = None,
    policy: RoutingPolicy | str = RoutingPolicy.VEHICLE_AWARE,
    excluded_segment_ids: Collection[str] | None = None,
    scenario_overrides: Mapping[str, Any] | Sequence[Mapping[str, Any]] | None = None,
    reference_time: datetime | None = None,
    vehicle_profile: VehicleProfile | None = None,
) -> dict[str, Any]:
    """Identify boundary edges separating vehicle-reachable nodes from destination."""
    veh_cat = parse_vehicle_category(vehicle)
    parsed_policy = parse_routing_policy(policy)

    if road_graph.node_count == 0:
        raise InvalidNetworkError("Cannot detect boundary on an empty network.")
    if origin_node_id not in road_graph.graph:
        raise RoutingError(f"Origin node '{origin_node_id}' does not exist.", code="node_not_found")
    if destination_node_id not in road_graph.graph:
        raise RoutingError(f"Destination node '{destination_node_id}' does not exist.", code="node_not_found")

    profile = vehicle_profile or load_vehicle_profiles()[veh_cat]
    explicit_closures = {str(s) for s in (excluded_segment_ids or ())}
    scenario_map = _normalize_scenario_overrides(scenario_overrides)

    filtered_graph, decisions, _costs = _build_filtered_cost_graph(
        road_graph,
        profile=profile,
        policy=parsed_policy,
        assessments=assessments,
        explicit_closures=explicit_closures,
        scenario_map=scenario_map,
        reference_time=reference_time,
        weights=CostWeightsConfig(),
    )

    reachable_from_origin = {origin_node_id} | nx.descendants(
        filtered_graph, origin_node_id
    )
    destination_reachable = destination_node_id in reachable_from_origin

    # Reverse reachability from destination on baseline graph *outside* reachable_from_origin
    # so dead-end side spurs whose only path to destination goes back through origin are excluded.
    outside_view = nx.subgraph_view(
        road_graph.graph,
        filter_node=lambda n: n not in reachable_from_origin,
    )
    can_reach_dest_ref = (
        {destination_node_id} | nx.ancestors(outside_view, destination_node_id)
        if destination_node_id in outside_view
        else set()
    )

    boundary_edges: list[dict[str, Any]] = []
    seen_boundary_sigs: set[tuple[str, str, str]] = set()

    if not destination_reachable:
        for u in sorted(reachable_from_origin):
            for v, key_map in road_graph.graph.adj[u].items():
                if v in reachable_from_origin:
                    continue
                if v not in can_reach_dest_ref:
                    continue
                for key, data in key_map.items():
                    sid = str(key)
                    dec = decisions.get(sid)
                    if dec is None or dec.is_traversable:
                        continue
                    sig = (u, str(v), sid)
                    if sig in seen_boundary_sigs:
                        continue
                    seen_boundary_sigs.add(sig)
                    u_attrs = road_graph.graph.nodes[u]
                    boundary_edges.append(
                        {
                            "reachable_boundary_node_id": u,
                            "reachable_boundary_node_name": u_attrs.get("name", u),
                            "coordinates": [float(u_attrs["lon"]), float(u_attrs["lat"])],
                            "restricted_segment_id": sid,
                            "restricted_segment_name": data.get("name", sid),
                            "unreachable_neighbor_node_id": str(v),
                            "reason_codes": [c.value for c in dec.reason_codes],
                            "explanations": list(dec.explanations),
                            "uncertainty_flags": list(dec.uncertainty_flags),
                            "relevant_to_destination": True,
                        }
                    )

    boundary_edges.sort(
        key=lambda b: (
            b["reachable_boundary_node_id"],
            b["restricted_segment_id"],
            b["unreachable_neighbor_node_id"],
        )
    )

    return {
        "origin_node_id": origin_node_id,
        "destination_node_id": destination_node_id,
        "vehicle": veh_cat.value,
        "policy": parsed_policy.value,
        "destination_reachable": destination_reachable,
        "reachable_node_count": len(reachable_from_origin),
        "unreachable_node_count": road_graph.node_count - len(reachable_from_origin),
        "boundary_edges": boundary_edges,
        "is_unique_bottleneck": len(boundary_edges) == 1,
        "boundary_node_ids": sorted(
            {b["reachable_boundary_node_id"] for b in boundary_edges}
        ),
    }
