"""Route comparison and multi-vehicle comparison engines."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Collection, Mapping, Sequence

from .constants import VehicleCategory
from .graph_builder import VillageRoadGraph
from .interfaces import VehicleSuitabilityAssessment
from .routing_policy import CostWeightsConfig, RoutingPolicy
from .shortest_path import calculate_shortest_path
from .vehicle_profiles import VehicleProfile
from .vehicle_routing import calculate_vehicle_route


def compare_routes(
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
    algorithm: str = "dijkstra",
    cost_weights: CostWeightsConfig | None = None,
) -> dict[str, Any]:
    """Compare the shortest-distance reference route against a vehicle-aware route."""
    reference_route = calculate_shortest_path(
        road_graph,
        origin_node_id,
        destination_node_id,
        algorithm=algorithm,
        excluded_segment_ids=excluded_segment_ids,
    )
    vehicle_route = calculate_vehicle_route(
        road_graph,
        origin_node_id,
        destination_node_id,
        vehicle=vehicle,
        policy=policy,
        assessments=assessments,
        excluded_segment_ids=excluded_segment_ids,
        scenario_overrides=scenario_overrides,
        reference_time=reference_time,
        algorithm=algorithm,
        cost_weights=cost_weights,
    )

    ref_ok = reference_route.get("status") == "route_found"
    veh_ok = vehicle_route.get("status") == "route_found"

    distance_diff_m: float | None = None
    increase_pct: float | None = None
    if ref_ok and veh_ok:
        ref_d = float(reference_route["total_distance_m"])
        veh_d = float(vehicle_route["total_distance_m"])
        distance_diff_m = round(veh_d - ref_d, 2)
        if ref_d > 0.0:
            increase_pct = round((distance_diff_m / ref_d) * 100.0, 2)
    elif (
        reference_route.get("status") == "same_location"
        and vehicle_route.get("status") == "same_location"
    ):
        distance_diff_m = 0.0
        increase_pct = 0.0

    ref_segs = list(reference_route.get("segment_ids", []))
    veh_segs = list(vehicle_route.get("segment_ids", []))
    removed_from_ref = [s for s in ref_segs if s not in veh_segs]
    added_in_veh = [s for s in veh_segs if s not in ref_segs]

    avoided_on_ref = vehicle_route.get("explanation_details", {}).get(
        "avoided_on_reference_route", []
    )
    avoided_segments = [
        {
            "segment_id": item["segment_id"],
            "reason": item["reason_codes"][0] if item["reason_codes"] else "RESTRICTED",
            "reason_codes": item["reason_codes"],
        }
        for item in avoided_on_ref
    ]

    return {
        "vehicle": vehicle_route["vehicle"],
        "policy": vehicle_route["policy"],
        "reference_route": reference_route,
        "vehicle_route": vehicle_route,
        "distance_difference_m": distance_diff_m,
        "distance_increase_percent": increase_pct,
        "avoided_segments": avoided_segments,
        "changed_segments": {
            "removed_from_reference": removed_from_ref,
            "added_in_vehicle_route": added_in_veh,
        },
        "risk_penalties": vehicle_route.get("cost_breakdown", []),
        "evidence_limitations": vehicle_route.get("evidence_limitations", []),
        "explanation": vehicle_route.get("explanation", ""),
    }


def compare_vehicles(
    road_graph: VillageRoadGraph,
    origin_node_id: str,
    destination_node_id: str,
    *,
    vehicles: Sequence[VehicleCategory | str] = (
        VehicleCategory.TWO_WHEELER,
        VehicleCategory.CAR,
        VehicleCategory.AMBULANCE,
        VehicleCategory.FIRE_TRUCK,
    ),
    assessments: Sequence[VehicleSuitabilityAssessment | Mapping[str, Any]] | None = None,
    policy: RoutingPolicy | str = RoutingPolicy.VEHICLE_AWARE,
    excluded_segment_ids: Collection[str] | None = None,
    scenario_overrides: Mapping[str, Any] | Sequence[Mapping[str, Any]] | None = None,
    reference_time: datetime | None = None,
    algorithm: str = "dijkstra",
    profile_registry: Mapping[VehicleCategory, VehicleProfile] | None = None,
    cost_weights: CostWeightsConfig | None = None,
) -> list[dict[str, Any]]:
    """Run independent vehicle-aware routing across multiple vehicle categories."""
    rows: list[dict[str, Any]] = []
    for veh in vehicles:
        res = calculate_vehicle_route(
            road_graph,
            origin_node_id,
            destination_node_id,
            vehicle=veh,
            policy=policy,
            assessments=assessments,
            excluded_segment_ids=excluded_segment_ids,
            scenario_overrides=scenario_overrides,
            reference_time=reference_time,
            algorithm=algorithm,
            profile_registry=profile_registry,
            cost_weights=cost_weights,
        )
        metrics = res.get("metrics") or {}
        avoided_on_ref = res.get("explanation_details", {}).get(
            "avoided_on_reference_route", []
        )
        rows.append(
            {
                "vehicle": res["vehicle"],
                "status": res["status"],
                "no_route_reason": res.get("no_route_reason"),
                "segment_ids": res["segment_ids"],
                "total_distance_m": res["total_distance_m"],
                "routing_cost": res["routing_cost"],
                "min_known_width_m": metrics.get("min_known_width_m"),
                "geometry": res.get("geometry"),
                "excluded_segments": avoided_on_ref or res.get("excluded_segments", []),
                "explanation": res["explanation"],
                "evidence_limitations": res.get("evidence_limitations", []),
                "uncertainty_flags": res.get("uncertainty_flags", []),
            }
        )
    return rows
