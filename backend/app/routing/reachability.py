"""Vehicle-aware directed reachability analysis."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Collection, Mapping, Sequence

import networkx as nx

from .alternatives import _build_filtered_cost_graph
from .constants import VehicleCategory
from .exceptions import InvalidNetworkError, RoadSegmentNotFoundError, RoutingError
from .graph_builder import VillageRoadGraph
from .interfaces import VehicleSuitabilityAssessment
from .routing_policy import CostWeightsConfig, RoutingPolicy, parse_routing_policy
from .vehicle_profiles import (
    VehicleProfile,
    load_vehicle_profiles,
    parse_vehicle_category,
)
from .vehicle_routing import _normalize_scenario_overrides


def analyze_reachability(
    road_graph: VillageRoadGraph,
    origin_node_id: str,
    *,
    vehicle: VehicleCategory | str = VehicleCategory.AMBULANCE,
    assessments: Sequence[VehicleSuitabilityAssessment | Mapping[str, Any]] | None = None,
    policy: RoutingPolicy | str = RoutingPolicy.VEHICLE_AWARE,
    excluded_segment_ids: Collection[str] | None = None,
    scenario_overrides: Mapping[str, Any] | Sequence[Mapping[str, Any]] | None = None,
    reference_time: datetime | None = None,
    vehicle_profile: VehicleProfile | None = None,
    residential_node_ids: Sequence[str] | None = None,
    facility_node_map: Mapping[str, str] | None = None,
    residential_id_map: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Compute directed reachable/unreachable nodes, segments, facilities, and residences."""
    veh_cat = parse_vehicle_category(vehicle)
    parsed_policy = parse_routing_policy(policy)

    if road_graph.node_count == 0:
        raise InvalidNetworkError("Cannot analyze reachability on an empty network.")
    if origin_node_id not in road_graph.graph:
        raise RoutingError(
            f"Origin node '{origin_node_id}' does not exist.",
            code="node_not_found",
            details={"node_id": origin_node_id},
        )

    explicit_closures: set[str] = set()
    if excluded_segment_ids:
        unknown = [str(s) for s in excluded_segment_ids if not road_graph.has_segment(str(s))]
        if unknown:
            raise RoadSegmentNotFoundError(f"Unknown excluded segment ID(s): {sorted(unknown)}.")
        explicit_closures = {str(s) for s in excluded_segment_ids}

    profile = vehicle_profile or load_vehicle_profiles()[veh_cat]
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

    reachable_nodes = sorted(
        {origin_node_id} | nx.descendants(filtered_graph, origin_node_id)
    )
    reachable_set = set(reachable_nodes)
    all_nodes = sorted(road_graph.graph.nodes)
    unreachable_nodes = [n for n in all_nodes if n not in reachable_set]

    # Physical segments reachable from origin (no double-counting bidirectional edges)
    reachable_seg_ids: set[str] = set()
    for u, v, key in filtered_graph.edges(keys=True):
        if u in reachable_set and v in reachable_set:
            reachable_seg_ids.add(str(key))

    physical_segs = road_graph.get_physical_segments()
    total_reachable_length_m = round(
        sum(
            float(s["length_m"])
            for s in physical_segs
            if str(s["segment_id"]) in reachable_seg_ids
        ),
        2,
    )

    # Facility reachability
    fac_map = dict(facility_node_map or {})
    if not fac_map:
        for nid, fids in road_graph.facility_nodes.items():
            for fid in fids:
                fac_map[fid] = nid
    reachable_facilities = sorted(
        fid for fid, nid in fac_map.items() if nid in reachable_set
    )
    unreachable_facilities = sorted(
        fid for fid, nid in fac_map.items() if nid not in reachable_set
    )

    # Residential reachability
    if residential_id_map:
        reachable_res = sorted(
            rid for rid, nid in residential_id_map.items() if nid in reachable_set
        )
        unreachable_res = sorted(
            rid for rid, nid in residential_id_map.items() if nid not in reachable_set
        )
    else:
        res_nodes = (
            list(residential_node_ids)
            if residential_node_ids is not None
            else [
                str(nid)
                for nid, attrs in road_graph.graph.nodes(data=True)
                if attrs.get("node_type") in {"residential_access", "dead_end"}
            ]
        )
        reachable_res = sorted(n for n in res_nodes if n in reachable_set)
        unreachable_res = sorted(n for n in res_nodes if n not in reachable_set)

    excluded_list = [
        d.to_dict() for d in decisions.values() if not d.is_traversable
    ]
    excluded_list.sort(key=lambda item: item["segment_id"])

    return {
        "origin_node_id": origin_node_id,
        "vehicle": veh_cat.value,
        "policy": parsed_policy.value,
        "reachable_node_ids": reachable_nodes,
        "unreachable_node_ids": unreachable_nodes,
        "reachable_segment_ids": sorted(reachable_seg_ids),
        "total_reachable_length_m": total_reachable_length_m,
        "reachable_facility_ids": reachable_facilities,
        "unreachable_facility_ids": unreachable_facilities,
        "reachable_residential_ids": reachable_res,
        "unreachable_residential_ids": unreachable_res,
        "excluded_segments": excluded_list,
    }


def get_reachable_nodes(
    road_graph: VillageRoadGraph,
    origin_node_id: str,
    *,
    vehicle: VehicleCategory | str = VehicleCategory.AMBULANCE,
    assessments: Sequence[VehicleSuitabilityAssessment | Mapping[str, Any]] | None = None,
    policy: RoutingPolicy | str = RoutingPolicy.VEHICLE_AWARE,
    excluded_segment_ids: Collection[str] | None = None,
) -> list[str]:
    return analyze_reachability(
        road_graph,
        origin_node_id,
        vehicle=vehicle,
        assessments=assessments,
        policy=policy,
        excluded_segment_ids=excluded_segment_ids,
    )["reachable_node_ids"]


def get_unreachable_nodes(
    road_graph: VillageRoadGraph,
    origin_node_id: str,
    *,
    vehicle: VehicleCategory | str = VehicleCategory.AMBULANCE,
    assessments: Sequence[VehicleSuitabilityAssessment | Mapping[str, Any]] | None = None,
    policy: RoutingPolicy | str = RoutingPolicy.VEHICLE_AWARE,
    excluded_segment_ids: Collection[str] | None = None,
) -> list[str]:
    return analyze_reachability(
        road_graph,
        origin_node_id,
        vehicle=vehicle,
        assessments=assessments,
        policy=policy,
        excluded_segment_ids=excluded_segment_ids,
    )["unreachable_node_ids"]


def get_reachable_facilities(
    road_graph: VillageRoadGraph,
    origin_node_id: str,
    *,
    vehicle: VehicleCategory | str = VehicleCategory.AMBULANCE,
    assessments: Sequence[VehicleSuitabilityAssessment | Mapping[str, Any]] | None = None,
    policy: RoutingPolicy | str = RoutingPolicy.VEHICLE_AWARE,
    excluded_segment_ids: Collection[str] | None = None,
) -> list[str]:
    return analyze_reachability(
        road_graph,
        origin_node_id,
        vehicle=vehicle,
        assessments=assessments,
        policy=policy,
        excluded_segment_ids=excluded_segment_ids,
    )["reachable_facility_ids"]


def get_reachable_residential_points(
    road_graph: VillageRoadGraph,
    origin_node_id: str,
    *,
    vehicle: VehicleCategory | str = VehicleCategory.AMBULANCE,
    assessments: Sequence[VehicleSuitabilityAssessment | Mapping[str, Any]] | None = None,
    policy: RoutingPolicy | str = RoutingPolicy.VEHICLE_AWARE,
    excluded_segment_ids: Collection[str] | None = None,
    residential_id_map: Mapping[str, str] | None = None,
) -> list[str]:
    return analyze_reachability(
        road_graph,
        origin_node_id,
        vehicle=vehicle,
        assessments=assessments,
        policy=policy,
        excluded_segment_ids=excluded_segment_ids,
        residential_id_map=residential_id_map,
    )["reachable_residential_ids"]
