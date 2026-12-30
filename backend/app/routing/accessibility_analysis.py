"""High-level accessibility analysis combining alternatives, reachability, boundary, and handover."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any, Collection, Mapping, Sequence

from .access_boundary import detect_access_boundary
from .alternatives import calculate_alternative_routes
from .constants import VehicleCategory
from .graph_builder import VillageRoadGraph
from .handover import find_handover_point
from .interfaces import VehicleSuitabilityAssessment
from .reachability import analyze_reachability
from .route_diversity import DiversityConfig
from .routing_policy import CostWeightsConfig, RoutingPolicy, parse_routing_policy
from .shortest_path import calculate_shortest_path
from .vehicle_profiles import VehicleProfile, parse_vehicle_category
from .vehicle_routing import _normalize_scenario_overrides


class AccessibilityStatus(StrEnum):
    DIRECT_ROUTE_AVAILABLE = "DIRECT_ROUTE_AVAILABLE"
    ALTERNATIVE_ROUTE_AVAILABLE = "ALTERNATIVE_ROUTE_AVAILABLE"
    VEHICLE_RESTRICTED = "VEHICLE_RESTRICTED"
    DESTINATION_DISCONNECTED = "DESTINATION_DISCONNECTED"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    HANDOVER_CANDIDATE_AVAILABLE = "HANDOVER_CANDIDATE_AVAILABLE"
    NO_ELIGIBLE_HANDOVER = "NO_ELIGIBLE_HANDOVER"
    INVALID_LOCATION = "INVALID_LOCATION"


def analyse_accessibility(
    road_graph: VillageRoadGraph,
    origin_node_id: str,
    destination_node_id: str,
    *,
    vehicle: VehicleCategory | str = VehicleCategory.AMBULANCE,
    assessments: Sequence[VehicleSuitabilityAssessment | Mapping[str, Any]] | None = None,
    policy: RoutingPolicy | str = RoutingPolicy.VEHICLE_AWARE,
    max_alternatives: int = 3,
    excluded_segment_ids: Collection[str] | None = None,
    scenario_overrides: Mapping[str, Any] | Sequence[Mapping[str, Any]] | None = None,
    handover_candidates: Sequence[Mapping[str, Any]] | None = None,
    reference_time: datetime | None = None,
    algorithm: str = "dijkstra",
    diversity_config: DiversityConfig | None = None,
    vehicle_profile: VehicleProfile | None = None,
    cost_weights: CostWeightsConfig | None = None,
    include_reachability: bool = True,
) -> dict[str, Any]:
    """Unified Phase 5 accessibility evaluation for an origin-destination pair."""
    veh_cat = parse_vehicle_category(vehicle)
    parsed_policy = parse_routing_policy(policy)

    if origin_node_id not in road_graph.graph or destination_node_id not in road_graph.graph:
        return {
            "accessibility_status": AccessibilityStatus.INVALID_LOCATION.value,
            "inaccessibility_cause": "node_not_found",
            "handover_status": "not_evaluated",
            "vehicle": veh_cat.value,
            "policy": parsed_policy.value,
            "origin_node_id": origin_node_id,
            "destination_node_id": destination_node_id,
            "explanation": "Origin or destination node does not exist in the road network.",
        }

    scenario_map = _normalize_scenario_overrides(scenario_overrides)
    ref_closures = set(str(s) for s in (excluded_segment_ids or ())) | {
        sid for sid, item in scenario_map.items() if item.get("closed")
    }
    reference_route = calculate_shortest_path(
        road_graph,
        origin_node_id,
        destination_node_id,
        algorithm=algorithm,
        excluded_segment_ids=sorted(ref_closures) if ref_closures else None,
    )

    alt_bundle = calculate_alternative_routes(
        road_graph,
        origin_node_id,
        destination_node_id,
        vehicle=veh_cat,
        assessments=assessments,
        policy=parsed_policy,
        max_alternatives=max_alternatives,
        excluded_segment_ids=excluded_segment_ids,
        scenario_overrides=scenario_overrides,
        reference_time=reference_time,
        algorithm=algorithm,
        diversity_config=diversity_config,
        vehicle_profile=vehicle_profile,
        cost_weights=cost_weights,
    )

    primary = alt_bundle["primary_route"]
    alternatives = alt_bundle["alternatives"]

    reachability = (
        analyze_reachability(
            road_graph,
            origin_node_id,
            vehicle=veh_cat,
            assessments=assessments,
            policy=parsed_policy,
            excluded_segment_ids=excluded_segment_ids,
            scenario_overrides=scenario_overrides,
            reference_time=reference_time,
            vehicle_profile=vehicle_profile,
        )
        if include_reachability
        else None
    )

    if primary["status"] in {"route_found", "same_location"}:
        acc_status = (
            AccessibilityStatus.ALTERNATIVE_ROUTE_AVAILABLE
            if len(alternatives) > 0
            else AccessibilityStatus.DIRECT_ROUTE_AVAILABLE
        )
        return {
            "accessibility_status": acc_status.value,
            "direct_route_available": True,
            "inaccessibility_cause": None,
            "handover_status": "not_required",
            "vehicle": veh_cat.value,
            "policy": parsed_policy.value,
            "origin_node_id": origin_node_id,
            "destination_node_id": destination_node_id,
            "reference_route": reference_route,
            "primary_route": primary,
            "alternatives": alternatives,
            "search_metadata": alt_bundle["search_metadata"],
            "handover": None,
            "boundary": None,
            "reachability": reachability,
            "explanation": primary["explanation"],
        }

    # Direct access unavailable -> evaluate boundary & handover
    cause = str(primary.get("no_route_reason", "vehicle_unsuitable"))
    handover = find_handover_point(
        road_graph,
        origin_node_id,
        destination_node_id,
        vehicle=veh_cat,
        assessments=assessments,
        policy=parsed_policy,
        handover_candidates=handover_candidates,
        excluded_segment_ids=excluded_segment_ids,
        scenario_overrides=scenario_overrides,
        reference_time=reference_time,
        algorithm=algorithm,
        vehicle_profile=vehicle_profile,
        cost_weights=cost_weights,
    )
    boundary = handover.get("boundary") or detect_access_boundary(
        road_graph,
        origin_node_id,
        destination_node_id,
        vehicle=veh_cat,
        assessments=assessments,
        policy=parsed_policy,
        excluded_segment_ids=excluded_segment_ids,
        scenario_overrides=scenario_overrides,
        reference_time=reference_time,
        vehicle_profile=vehicle_profile,
    )

    if cause == "insufficient_evidence":
        acc_status = AccessibilityStatus.INSUFFICIENT_EVIDENCE
    elif cause in {"disconnected_network", "confirmed_closures", "scenario_disconnection"}:
        acc_status = AccessibilityStatus.DESTINATION_DISCONNECTED
    else:
        acc_status = AccessibilityStatus.VEHICLE_RESTRICTED

    return {
        "accessibility_status": acc_status.value,
        "direct_route_available": False,
        "inaccessibility_cause": cause,
        "handover_status": handover["status"],
        "vehicle": veh_cat.value,
        "policy": parsed_policy.value,
        "origin_node_id": origin_node_id,
        "destination_node_id": destination_node_id,
        "reference_route": reference_route,
        "primary_route": primary,
        "alternatives": [],
        "search_metadata": alt_bundle["search_metadata"],
        "handover": handover,
        "boundary": boundary,
        "reachability": reachability,
        "explanation": handover["explanation"],
    }
