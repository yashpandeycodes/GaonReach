"""Emergency handover candidate validation, ranking, and remaining distance."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Collection, Mapping, Sequence

from .access_boundary import detect_access_boundary
from .constants import VehicleCategory
from .data_generation.geometry_utils import compute_geodesic_distance_m
from .exceptions import InvalidNetworkError, RoutingError
from .graph_builder import VillageRoadGraph
from .interfaces import VehicleSuitabilityAssessment
from .routing_policy import CostWeightsConfig, RoutingPolicy, parse_routing_policy
from .shortest_path import calculate_shortest_path
from .vehicle_profiles import (
    VehicleProfile,
    load_vehicle_profiles,
    parse_vehicle_category,
)
from .vehicle_routing import _normalize_scenario_overrides, calculate_vehicle_route

DEFAULT_HANDOVER_CANDIDATES_PATH = (
    Path(__file__).resolve().parents[3]
    / "datasets"
    / "gis"
    / "synthetic"
    / "handover_candidates.json"
)

VERIFICATION_RANK: dict[str, int] = {
    "field_verified": 0,
    "simulated_verified": 1,
    "unverified": 2,
    "unknown": 3,
    "rejected": 99,
}


def load_handover_candidates(path: Path | str | None = None) -> list[dict[str, Any]]:
    """Load synthetic handover candidates from JSON."""
    target = Path(path) if path is not None else DEFAULT_HANDOVER_CANDIDATES_PATH
    if not target.is_file():
        raise FileNotFoundError(f"Handover candidates file not found: {target}")
    payload = json.loads(target.read_text(encoding="utf-8"))
    candidates = payload.get("candidates", [])
    if not isinstance(candidates, list):
        raise InvalidNetworkError("handover_candidates.json must contain a 'candidates' list.")
    return candidates


def find_handover_point(
    road_graph: VillageRoadGraph,
    origin_node_id: str,
    destination_node_id: str,
    *,
    vehicle: VehicleCategory | str = VehicleCategory.AMBULANCE,
    assessments: Sequence[VehicleSuitabilityAssessment | Mapping[str, Any]] | None = None,
    policy: RoutingPolicy | str = RoutingPolicy.VEHICLE_AWARE,
    handover_candidates: Sequence[Mapping[str, Any]] | None = None,
    excluded_segment_ids: Collection[str] | None = None,
    scenario_overrides: Mapping[str, Any] | Sequence[Mapping[str, Any]] | None = None,
    reference_time: datetime | None = None,
    algorithm: str = "dijkstra",
    vehicle_profile: VehicleProfile | None = None,
    cost_weights: CostWeightsConfig | None = None,
) -> dict[str, Any]:
    """Evaluate designated handover candidates when direct vehicle access fails."""
    veh_cat = parse_vehicle_category(vehicle)
    parsed_policy = parse_routing_policy(policy)

    if road_graph.node_count == 0:
        raise InvalidNetworkError("Cannot evaluate handover on an empty network.")
    if origin_node_id not in road_graph.graph:
        raise RoutingError(f"Origin node '{origin_node_id}' does not exist.", code="node_not_found")
    if destination_node_id not in road_graph.graph:
        raise RoutingError(f"Destination node '{destination_node_id}' does not exist.", code="node_not_found")

    direct_route = calculate_vehicle_route(
        road_graph,
        origin_node_id,
        destination_node_id,
        vehicle=veh_cat,
        policy=parsed_policy,
        assessments=assessments,
        excluded_segment_ids=excluded_segment_ids,
        scenario_overrides=scenario_overrides,
        reference_time=reference_time,
        algorithm=algorithm,
        vehicle_profile=vehicle_profile,
        cost_weights=cost_weights,
    )

    if direct_route["status"] in {"route_found", "same_location"}:
        return {
            "status": "direct_route_available",
            "vehicle": veh_cat.value,
            "policy": parsed_policy.value,
            "origin_node_id": origin_node_id,
            "destination_node_id": destination_node_id,
            "direct_access": True,
            "handover_required": False,
            "handover_candidate": None,
            "vehicle_route": direct_route,
            "remaining_network_distance_m": 0.0,
            "remaining_access_verified": True,
            "requires_human_confirmation": False,
            "explanation": "Direct vehicle route is available; no handover required.",
        }

    candidates = (
        list(handover_candidates)
        if handover_candidates is not None
        else load_handover_candidates()
    )
    scenario_map = _normalize_scenario_overrides(scenario_overrides)
    ref_closures = set(str(s) for s in (excluded_segment_ids or ())) | {
        sid for sid, item in scenario_map.items() if item.get("closed")
    }

    boundary = detect_access_boundary(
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

    dest_attrs = road_graph.graph.nodes[destination_node_id]
    dest_coords = (float(dest_attrs["lon"]), float(dest_attrs["lat"]))

    eligible_verified: list[dict[str, Any]] = []
    unverified_reachable: list[dict[str, Any]] = []
    rejected_candidates: list[dict[str, Any]] = []

    for cand in candidates:
        cid = str(cand.get("candidate_id", ""))
        nid = str(cand.get("node_id", ""))
        ver_state = str(cand.get("verification_state", "unknown")).lower()
        supported_vehicles = [str(v).lower() for v in cand.get("supported_vehicles", [])]

        if nid not in road_graph.graph:
            rejected_candidates.append({"candidate_id": cid, "reason": "node_not_in_graph"})
            continue
        if ver_state == "rejected":
            rejected_candidates.append({"candidate_id": cid, "reason": "candidate_rejected"})
            continue
        if supported_vehicles and veh_cat.value not in supported_vehicles:
            rejected_candidates.append({"candidate_id": cid, "reason": "vehicle_not_supported_at_site"})
            continue

        # Check vehicle reachability to candidate
        veh_to_cand = calculate_vehicle_route(
            road_graph,
            origin_node_id,
            nid,
            vehicle=veh_cat,
            policy=parsed_policy,
            assessments=assessments,
            excluded_segment_ids=excluded_segment_ids,
            scenario_overrides=scenario_overrides,
            reference_time=reference_time,
            algorithm=algorithm,
            vehicle_profile=vehicle_profile,
            cost_weights=cost_weights,
        )
        if veh_to_cand["status"] not in {"route_found", "same_location"}:
            rejected_candidates.append(
                {
                    "candidate_id": cid,
                    "node_id": nid,
                    "reason": f"unreachable_by_{veh_cat.value}",
                }
            )
            continue

        # Check remaining mapped network distance (respecting closures — never invent across closed bridge!)
        rem_route = calculate_shortest_path(
            road_graph,
            nid,
            destination_node_id,
            algorithm=algorithm,
            excluded_segment_ids=sorted(ref_closures) if ref_closures else None,
        )
        if rem_route["status"] not in {"route_found", "same_location"}:
            rejected_candidates.append(
                {
                    "candidate_id": cid,
                    "node_id": nid,
                    "reason": "no_mapped_network_connection_to_destination",
                }
            )
            continue

        node_attrs = road_graph.graph.nodes[nid]
        cand_coords = [float(node_attrs["lon"]), float(node_attrs["lat"])]
        straight_m = round(compute_geodesic_distance_m(cand_coords, dest_coords), 2)
        rem_dist_m = float(rem_route["total_distance_m"])

        entry = {
            "candidate_id": cid,
            "node_id": nid,
            "name": str(cand.get("name", node_attrs.get("name", nid))),
            "category": str(cand.get("category", "handover_candidate")),
            "coordinates": cand_coords,
            "verification_status": ver_state,
            "is_simulated": bool(cand.get("is_simulated", True)),
            "source": str(cand.get("source", "synthetic")),
            "vehicle_route": {
                "distance_m": float(veh_to_cand["total_distance_m"]),
                "routing_cost": float(veh_to_cand["routing_cost"]),
                "segment_ids": veh_to_cand["segment_ids"],
                "geometry": veh_to_cand.get("geometry"),
            },
            "remaining_network_distance_m": rem_dist_m,
            "remaining_network_segment_ids": rem_route["segment_ids"],
            "remaining_network_geometry": rem_route.get("geometry"),
            "remaining_access_verified": False,
            "remaining_distance_label": "Remaining mapped network distance — access unverified.",
            "straight_line_distance_m": straight_m,
            "requires_human_confirmation": True,
        }

        if ver_state in {"field_verified", "simulated_verified"}:
            eligible_verified.append(entry)
        else:
            unverified_reachable.append(entry)

    def _rank_key(item: dict[str, Any]) -> tuple[Any, ...]:
        return (
            VERIFICATION_RANK.get(item["verification_status"], 50),
            float(item["remaining_network_distance_m"]),
            float(item["vehicle_route"]["routing_cost"]),
            item["candidate_id"],
        )

    eligible_verified.sort(key=_rank_key)
    unverified_reachable.sort(key=_rank_key)

    restriction_reason = direct_route.get("no_route_reason", "vehicle_unsuitable")

    if eligible_verified:
        best = eligible_verified[0]
        return {
            "status": "handover_candidate_available",
            "vehicle": veh_cat.value,
            "policy": parsed_policy.value,
            "origin_node_id": origin_node_id,
            "destination_node_id": destination_node_id,
            "direct_access": False,
            "handover_required": True,
            "restriction_reason": restriction_reason,
            "handover_candidate": best,
            "alternative_candidates": eligible_verified[1:],
            "unverified_candidates": unverified_reachable,
            "rejected_candidates": rejected_candidates,
            "vehicle_route": best["vehicle_route"],
            "remaining_network_distance_m": best["remaining_network_distance_m"],
            "remaining_access_verified": False,
            "requires_human_confirmation": True,
            "boundary": boundary,
            "explanation": (
                f"Direct {veh_cat.value} access to {destination_node_id} is unavailable "
                f"({restriction_reason}). Nearest eligible handover candidate is "
                f"{best['name']} ({best['candidate_id']} at {best['node_id']}, "
                f"{best['verification_status']}), reached in {best['vehicle_route']['distance_m']:.2f} m "
                f"with {best['remaining_network_distance_m']:.2f} m remaining mapped network distance "
                "(access unverified; requires human field confirmation)."
            ),
        }

    return {
        "status": "no_eligible_handover",
        "vehicle": veh_cat.value,
        "policy": parsed_policy.value,
        "origin_node_id": origin_node_id,
        "destination_node_id": destination_node_id,
        "direct_access": False,
        "handover_required": True,
        "restriction_reason": restriction_reason,
        "handover_candidate": None,
        "alternative_candidates": [],
        "unverified_candidates_requiring_confirmation": unverified_reachable,
        "rejected_candidates": rejected_candidates,
        "remaining_network_distance_m": None,
        "remaining_access_verified": False,
        "requires_human_confirmation": True,
        "boundary": boundary,
        "explanation": (
            f"Direct {veh_cat.value} access to {destination_node_id} is unavailable "
            f"({restriction_reason}), and no verified handover candidate is reachable "
            "with a connected remaining path."
            + (
                f" {len(unverified_reachable)} unverified candidate(s) exist requiring field confirmation."
                if unverified_reachable
                else ""
            )
        ),
    }
