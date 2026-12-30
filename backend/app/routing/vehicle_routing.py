"""Vehicle-aware routing engine built on top of Phase 3 MultiDiGraph search."""

from __future__ import annotations

import copy
from datetime import datetime
from typing import Any, Collection, Mapping, Sequence

import networkx as nx

from .constants import VehicleCategory
from .constraint_engine import (
    ConstraintClassification,
    ReasonCode,
    SegmentConstraintDecision,
    evaluate_segment_constraint,
)
from .edge_cost import compute_edge_cost_breakdown
from .exceptions import InvalidNetworkError, RoadSegmentNotFoundError, RoutingError
from .graph_builder import VillageRoadGraph
from .interfaces import VehicleSuitabilityAssessment
from .route_explanation import build_vehicle_route_explanation
from .route_geometry import build_route_geometry
from .route_metrics import compute_route_metrics
from .routing_policy import CostWeightsConfig, RoutingPolicy, parse_routing_policy
from .shortest_path import (
    _search_multidigraph,
    _validate_algorithm,
    calculate_shortest_path,
)
from .suitability_adapter import normalize_suitability_assessments
from .vehicle_profiles import (
    VehicleProfile,
    load_vehicle_profiles,
    parse_vehicle_category,
)


def _normalize_scenario_overrides(
    scenario_overrides: Mapping[str, Any] | Sequence[Mapping[str, Any]] | None,
) -> dict[str, dict[str, Any]]:
    if not scenario_overrides:
        return {}
    if isinstance(scenario_overrides, Mapping):
        if "affected_segments" in scenario_overrides and isinstance(
            scenario_overrides["affected_segments"], list
        ):
            return {
                str(item["segment_id"]): dict(item)
                for item in scenario_overrides["affected_segments"]
                if "segment_id" in item
            }
        return {str(k): dict(v) for k, v in scenario_overrides.items()}
    return {
        str(item["segment_id"]): dict(item)
        for item in scenario_overrides
        if "segment_id" in item
    }


def _classify_no_route_reason(
    road_graph: VillageRoadGraph,
    origin_node_id: str,
    destination_node_id: str,
    decisions: Mapping[str, SegmentConstraintDecision],
    policy: RoutingPolicy,
    scenario_map: Mapping[str, Any],
    explicit_closures: Collection[str],
) -> str:
    base_reachable = nx.has_path(road_graph.graph, origin_node_id, destination_node_id)
    if not base_reachable:
        return "disconnected_network"

    excluded = [d for d in decisions.values() if not d.is_traversable]
    if policy == RoutingPolicy.EVIDENCE_STRICT and any(
        d.classification == ConstraintClassification.INSUFFICIENT_EVIDENCE
        for d in excluded
    ):
        return "insufficient_evidence"

    if scenario_map and any(
        ReasonCode.SCENARIO_RESTRICTION in d.reason_codes for d in excluded
    ):
        return "scenario_disconnection"

    if explicit_closures and any(
        ReasonCode.ROAD_CLOSED in d.reason_codes for d in excluded
    ):
        return "confirmed_closures"

    if any(
        r in d.reason_codes
        for d in excluded
        for r in (
            ReasonCode.INSUFFICIENT_WIDTH,
            ReasonCode.VEHICLE_RESTRICTED,
            ReasonCode.UNSUITABLE_SURFACE,
            ReasonCode.OBSTRUCTION_REPORTED,
        )
    ):
        return "vehicle_unsuitable"

    return "confirmed_closures"


def calculate_vehicle_route(
    road_graph: VillageRoadGraph,
    origin_node_id: str,
    destination_node_id: str,
    *,
    vehicle: VehicleCategory | str = VehicleCategory.AMBULANCE,
    policy: RoutingPolicy | str = RoutingPolicy.VEHICLE_AWARE,
    assessments: Sequence[VehicleSuitabilityAssessment | Mapping[str, Any]] | None = None,
    excluded_segment_ids: Collection[str] | None = None,
    scenario_overrides: Mapping[str, Any] | Sequence[Mapping[str, Any]] | None = None,
    reference_time: datetime | None = None,
    algorithm: str = "dijkstra",
    vehicle_profile: VehicleProfile | None = None,
    profile_registry: Mapping[VehicleCategory, VehicleProfile] | None = None,
    cost_weights: CostWeightsConfig | None = None,
) -> dict[str, Any]:
    """Compute a vehicle-aware, explainable route without mutating ``road_graph``."""
    algo = _validate_algorithm(algorithm)
    veh_cat = parse_vehicle_category(vehicle)
    parsed_policy = parse_routing_policy(policy)

    if road_graph.node_count == 0:
        raise InvalidNetworkError("Cannot compute route on an empty road network.")
    if origin_node_id not in road_graph.graph:
        raise RoutingError(
            f"Origin node '{origin_node_id}' does not exist.",
            code="node_not_found",
            details={"node_id": origin_node_id},
        )
    if destination_node_id not in road_graph.graph:
        raise RoutingError(
            f"Destination node '{destination_node_id}' does not exist.",
            code="node_not_found",
            details={"node_id": destination_node_id},
        )

    explicit_closures: set[str] = set()
    if excluded_segment_ids:
        unknown = [str(s) for s in excluded_segment_ids if not road_graph.has_segment(str(s))]
        if unknown:
            raise RoadSegmentNotFoundError(
                f"Unknown excluded segment ID(s): {sorted(unknown)}.",
                details={"unknown_segment_ids": sorted(unknown)},
            )
        explicit_closures = {str(s) for s in excluded_segment_ids}

    if vehicle_profile is not None:
        profile = vehicle_profile
    else:
        registry = profile_registry or load_vehicle_profiles()
        profile = registry[veh_cat]

    weights = cost_weights or CostWeightsConfig()
    scenario_map = _normalize_scenario_overrides(scenario_overrides)

    # Compute shortest-distance reference route (respecting explicit/scenario closures)
    ref_closures = set(explicit_closures) | {
        sid for sid, item in scenario_map.items() if item.get("closed")
    }
    reference_route = calculate_shortest_path(
        road_graph,
        origin_node_id,
        destination_node_id,
        algorithm=algo,
        excluded_segment_ids=sorted(ref_closures) if ref_closures else None,
    )

    if origin_node_id == destination_node_id:
        node = road_graph.graph.nodes[origin_node_id]
        res = {
            "status": "same_location",
            "vehicle": veh_cat.value,
            "policy": parsed_policy.value,
            "algorithm": algo,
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
            "excluded_segments": [],
            "cost_breakdown": [],
            "metrics": compute_route_metrics([]),
            "uncertainty_flags": [],
            "evidence_limitations": [],
            "provenance": road_graph.provenance,
            "is_vehicle_aware": parsed_policy != RoutingPolicy.SHORTEST_DISTANCE,
        }
        expl = build_vehicle_route_explanation(
            profile=profile,
            policy=parsed_policy,
            vehicle_route=res,
            reference_route=reference_route,
            decisions={},
            cost_breakdowns=[],
        )
        res["explanation"] = expl["summary"]
        res["explanation_details"] = expl
        return res

    norm_assessments = normalize_suitability_assessments(
        assessments, vehicle=veh_cat, reference_time=reference_time
    )

    # Evaluate physical segments once per request (no mutation of baseline graph)
    decisions: dict[str, SegmentConstraintDecision] = {}
    costs_by_seg: dict[str, dict[str, Any]] = {}
    for seg in road_graph.get_physical_segments():
        sid = str(seg["segment_id"])
        ass = norm_assessments.get(sid)
        dec = evaluate_segment_constraint(
            seg,
            profile=profile,
            policy=parsed_policy,
            assessment=ass,
            explicit_closures=explicit_closures,
            scenario_overrides=scenario_map,
        )
        decisions[sid] = dec
        if dec.is_traversable:
            costs_by_seg[sid] = compute_edge_cost_breakdown(
                seg,
                policy=parsed_policy,
                weights=weights,
                assessment=ass,
                scenario_override=scenario_map.get(sid),
            )

    # Build lightweight non-mutating directed graph view/copy with computed routing_cost
    filtered_graph = nx.MultiDiGraph()
    for nid, attrs in road_graph.graph.nodes(data=True):
        filtered_graph.add_node(nid, **attrs)
    for u, v, key, data in road_graph.graph.edges(keys=True, data=True):
        sid = str(key)
        if not decisions[sid].is_traversable:
            continue
        edge_copy = dict(data)
        edge_copy["routing_cost"] = costs_by_seg[sid]["total_cost"]
        filtered_graph.add_edge(u, v, key=key, **edge_copy)

    edge_path = _search_multidigraph(
        filtered_graph,
        origin_node_id,
        destination_node_id,
        algo,
        weight_attr="routing_cost",
    )

    excluded_list = [
        d.to_dict() for d in decisions.values() if not d.is_traversable
    ]
    excluded_list.sort(key=lambda item: item["segment_id"])

    if edge_path is None:
        no_route_reason = _classify_no_route_reason(
            road_graph,
            origin_node_id,
            destination_node_id,
            decisions,
            parsed_policy,
            scenario_map,
            explicit_closures,
        )
        res = {
            "status": "no_supported_route",
            "no_route_reason": no_route_reason,
            "vehicle": veh_cat.value,
            "policy": parsed_policy.value,
            "algorithm": algo,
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
            "excluded_segments": excluded_list,
            "cost_breakdown": [],
            "uncertainty_flags": [],
            "evidence_limitations": [
                "Human field verification required before dispatching vehicle."
            ],
            "requires_human_verification": True,
            "provenance": road_graph.provenance,
            "is_vehicle_aware": parsed_policy != RoutingPolicy.SHORTEST_DISTANCE,
        }
        expl = build_vehicle_route_explanation(
            profile=profile,
            policy=parsed_policy,
            vehicle_route=res,
            reference_route=reference_route,
            decisions=decisions,
            cost_breakdowns=[],
        )
        res["explanation"] = expl["summary"]
        res["explanation_details"] = expl
        return res

    ordered_nodes = [origin_node_id] + [v for _u, v, _k in edge_path]
    ordered_segments = [k for _u, _v, k in edge_path]
    directed_edge_data = [
        copy.deepcopy(filtered_graph.edges[u, v, k]) for u, v, k in edge_path
    ]
    geometry = build_route_geometry(directed_edge_data)
    metrics = compute_route_metrics(directed_edge_data)

    cost_breakdowns = [costs_by_seg[k] for k in ordered_segments]
    total_cost = round(sum(float(b["total_cost"]) for b in cost_breakdowns), 2)
    route_uncertainty = sorted(
        {
            flag
            for sid in ordered_segments
            for flag in decisions[sid].uncertainty_flags
        }
    )

    metrics["routing_cost"] = total_cost
    metrics["uncertainty_flags"] = route_uncertainty

    directed_edge_summary = [
        {
            "from_node_id": u,
            "to_node_id": v,
            "segment_id": k,
            "name": data.get("name", k),
            "length_m": float(data["length_m"]),
            "routing_cost": costs_by_seg[k]["total_cost"],
            "is_reverse": bool(data.get("is_reverse", False)),
        }
        for (u, v, k), data in zip(edge_path, directed_edge_data)
    ]

    res = {
        "status": "route_found",
        "vehicle": veh_cat.value,
        "policy": parsed_policy.value,
        "algorithm": algo,
        "origin_node_id": origin_node_id,
        "destination_node_id": destination_node_id,
        "node_ids": ordered_nodes,
        "segment_ids": ordered_segments,
        "directed_edges": directed_edge_summary,
        "total_distance_m": metrics["total_distance_m"],
        "total_distance_km": metrics["total_distance_km"],
        "routing_cost": total_cost,
        "segment_count": metrics["segment_count"],
        "geometry": geometry,
        "excluded_segments": excluded_list,
        "cost_breakdown": cost_breakdowns,
        "metrics": metrics,
        "uncertainty_flags": route_uncertainty,
        "evidence_limitations": (
            ["Route includes segments with unverified, missing, or stale evidence."]
            if route_uncertainty
            else []
        ),
        "provenance": road_graph.provenance,
        "is_vehicle_aware": parsed_policy != RoutingPolicy.SHORTEST_DISTANCE,
    }
    expl = build_vehicle_route_explanation(
        profile=profile,
        policy=parsed_policy,
        vehicle_route=res,
        reference_route=reference_route,
        decisions=decisions,
        cost_breakdowns=cost_breakdowns,
    )
    res["explanation"] = expl["summary"]
    res["explanation_details"] = expl
    return res
