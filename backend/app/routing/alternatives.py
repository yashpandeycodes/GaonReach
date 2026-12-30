"""K-shortest loopless alternative routing (Yen's algorithm on MultiDiGraph).

Preserves exact parallel edge identity via ``(u, v, segment_id)`` tuples,
enforces Phase 4 vehicle constraints and edge costs, and filters candidates by
configurable distance-weighted overlap/diversity and detour limits.
"""

from __future__ import annotations

import copy
import heapq
from datetime import datetime
from typing import Any, Collection, Mapping, Sequence

import networkx as nx

from .constants import VehicleCategory
from .constraint_engine import SegmentConstraintDecision, evaluate_segment_constraint
from .edge_cost import compute_edge_cost_breakdown
from .exceptions import InvalidNetworkError, RoadSegmentNotFoundError, RoutingError
from .graph_builder import VillageRoadGraph
from .interfaces import VehicleSuitabilityAssessment
from .route_diversity import DiversityConfig, compute_route_overlap
from .route_geometry import build_route_geometry
from .route_metrics import compute_route_metrics
from .route_ranking import rank_and_enrich_alternatives
from .routing_policy import CostWeightsConfig, RoutingPolicy, parse_routing_policy
from .shortest_path import _search_multidigraph, _validate_algorithm
from .suitability_adapter import normalize_suitability_assessments
from .vehicle_profiles import (
    VehicleProfile,
    load_vehicle_profiles,
    parse_vehicle_category,
)
from .vehicle_routing import _normalize_scenario_overrides, calculate_vehicle_route


def _build_filtered_cost_graph(
    road_graph: VillageRoadGraph,
    *,
    profile: VehicleProfile,
    policy: RoutingPolicy,
    assessments: Sequence[VehicleSuitabilityAssessment | Mapping[str, Any]] | None,
    explicit_closures: Collection[str],
    scenario_map: Mapping[str, Mapping[str, Any]],
    reference_time: datetime | None,
    weights: CostWeightsConfig,
) -> tuple[nx.MultiDiGraph, dict[str, SegmentConstraintDecision], dict[str, dict[str, Any]]]:
    norm_assessments = normalize_suitability_assessments(
        assessments, vehicle=profile.vehicle_category, reference_time=reference_time
    )
    decisions: dict[str, SegmentConstraintDecision] = {}
    costs_by_seg: dict[str, dict[str, Any]] = {}

    for seg in road_graph.get_physical_segments():
        sid = str(seg["segment_id"])
        ass = norm_assessments.get(sid)
        dec = evaluate_segment_constraint(
            seg,
            profile=profile,
            policy=policy,
            assessment=ass,
            explicit_closures=explicit_closures,
            scenario_overrides=scenario_map,
        )
        decisions[sid] = dec
        if dec.is_traversable:
            costs_by_seg[sid] = compute_edge_cost_breakdown(
                seg,
                policy=policy,
                weights=weights,
                assessment=ass,
                scenario_override=scenario_map.get(sid),
            )

    filtered = nx.MultiDiGraph()
    for nid, attrs in road_graph.graph.nodes(data=True):
        filtered.add_node(nid, **attrs)
    for u, v, key, data in road_graph.graph.edges(keys=True, data=True):
        sid = str(key)
        if not decisions[sid].is_traversable:
            continue
        edge_copy = dict(data)
        edge_copy["routing_cost"] = costs_by_seg[sid]["total_cost"]
        filtered.add_edge(u, v, key=key, **edge_copy)

    return filtered, decisions, costs_by_seg


def _assemble_candidate_payload(
    filtered_graph: nx.MultiDiGraph,
    edge_path: list[tuple[str, str, str]],
    origin_node_id: str,
    *,
    veh_cat: VehicleCategory,
    parsed_policy: RoutingPolicy,
    decisions: Mapping[str, SegmentConstraintDecision],
    costs_by_seg: Mapping[str, Mapping[str, Any]],
    provenance: str,
) -> dict[str, Any]:
    ordered_nodes = [origin_node_id] + [v for _u, v, _k in edge_path]
    ordered_segments = [k for _u, _v, k in edge_path]
    directed_edge_data = [
        copy.deepcopy(filtered_graph.edges[u, v, k]) for u, v, k in edge_path
    ]
    geometry = build_route_geometry(directed_edge_data)
    metrics = compute_route_metrics(directed_edge_data)
    cost_breakdowns = [costs_by_seg[k] for k in ordered_segments]
    total_cost = round(sum(float(b["total_cost"]) for b in cost_breakdowns), 2)
    uncertainty = sorted(
        {flag for sid in ordered_segments for flag in decisions[sid].uncertainty_flags}
    )
    metrics["routing_cost"] = total_cost
    metrics["uncertainty_flags"] = uncertainty

    directed_summary = [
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

    return {
        "vehicle": veh_cat.value,
        "policy": parsed_policy.value,
        "node_ids": ordered_nodes,
        "segment_ids": ordered_segments,
        "edges": edge_path,
        "directed_edges": directed_summary,
        "total_distance_m": metrics["total_distance_m"],
        "routing_cost": total_cost,
        "geometry": geometry,
        "metrics": metrics,
        "uncertainty_flags": uncertainty,
        "is_vehicle_aware": parsed_policy != RoutingPolicy.SHORTEST_DISTANCE,
        "provenance": provenance,
    }


def calculate_alternative_routes(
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
    reference_time: datetime | None = None,
    algorithm: str = "dijkstra",
    diversity_config: DiversityConfig | None = None,
    vehicle_profile: VehicleProfile | None = None,
    cost_weights: CostWeightsConfig | None = None,
) -> dict[str, Any]:
    """Compute primary vehicle-aware route plus up to ``max_alternatives`` diverse alternatives."""
    algo = _validate_algorithm(algorithm)
    veh_cat = parse_vehicle_category(vehicle)
    parsed_policy = parse_routing_policy(policy)
    div_cfg = diversity_config or DiversityConfig(max_alternatives=max_alternatives)
    target_alt_count = max(0, max_alternatives)

    if road_graph.node_count == 0:
        raise InvalidNetworkError("Cannot compute alternatives on an empty road network.")
    if origin_node_id not in road_graph.graph:
        raise RoutingError(f"Origin node '{origin_node_id}' does not exist.", code="node_not_found")
    if destination_node_id not in road_graph.graph:
        raise RoutingError(f"Destination node '{destination_node_id}' does not exist.", code="node_not_found")

    explicit_closures: set[str] = set()
    if excluded_segment_ids:
        unknown = [str(s) for s in excluded_segment_ids if not road_graph.has_segment(str(s))]
        if unknown:
            raise RoadSegmentNotFoundError(f"Unknown excluded segment ID(s): {sorted(unknown)}.")
        explicit_closures = {str(s) for s in excluded_segment_ids}

    primary_route = calculate_vehicle_route(
        road_graph,
        origin_node_id,
        destination_node_id,
        vehicle=veh_cat,
        policy=parsed_policy,
        assessments=assessments,
        excluded_segment_ids=explicit_closures,
        scenario_overrides=scenario_overrides,
        reference_time=reference_time,
        algorithm=algo,
        vehicle_profile=vehicle_profile,
        cost_weights=cost_weights,
    )

    if primary_route["status"] != "route_found" or target_alt_count == 0:
        return {
            "primary_route": primary_route,
            "alternatives": [],
            "search_metadata": {
                "requested_alternatives": target_alt_count,
                "returned_alternatives": 0,
                "candidates_examined": 0,
                "search_limit_reached": False,
                "rejected_overlap_count": 0,
                "filtered_detour_count": 0,
                "limited_diversity_reason": (
                    "Primary route unavailable."
                    if primary_route["status"] != "route_found"
                    else "Zero alternatives requested."
                ),
            },
        }

    profile = vehicle_profile or load_vehicle_profiles()[veh_cat]
    weights = cost_weights or CostWeightsConfig()
    scenario_map = _normalize_scenario_overrides(scenario_overrides)

    filtered_graph, decisions, costs_by_seg = _build_filtered_cost_graph(
        road_graph,
        profile=profile,
        policy=parsed_policy,
        assessments=assessments,
        explicit_closures=explicit_closures,
        scenario_map=scenario_map,
        reference_time=reference_time,
        weights=weights,
    )

    physical_segs = road_graph.get_physical_segments()
    segment_lengths = {str(s["segment_id"]): float(s["length_m"]) for s in physical_segs}
    segment_names = {str(s["segment_id"]): str(s.get("name", s["segment_id"])) for s in physical_segs}

    # Reconstruct primary edge list from primary_route["directed_edges"]
    first_edges = [
        (e["from_node_id"], e["to_node_id"], e["segment_id"])
        for e in primary_route["directed_edges"]
    ]
    first_nodes = list(primary_route["node_ids"])

    accepted_paths: list[tuple[list[str], list[tuple[str, str, str]]]] = [
        (first_nodes, first_edges)
    ]
    seen_edge_tuples: set[tuple[tuple[str, str, str], ...]] = {tuple(first_edges)}

    # Candidate heap: (cost, dist, edge_tuple, node_list, edge_list)
    candidate_heap: list[
        tuple[float, float, tuple[tuple[str, str, str], ...], list[str], list[tuple[str, str, str]]]
    ] = []
    heap_seen: set[tuple[tuple[str, str, str], ...]] = {tuple(first_edges)}

    selected_alternatives: list[dict[str, Any]] = []
    candidates_examined = 0
    rejected_overlap = 0
    filtered_detour = 0
    search_limit_reached = False
    primary_cost = float(primary_route["routing_cost"])

    while len(selected_alternatives) < target_alt_count:
        if candidates_examined >= div_cfg.max_candidates:
            search_limit_reached = True
            break

        prev_nodes, prev_edges = accepted_paths[-1]
        for spur_idx in range(len(prev_edges)):
            spur_node = prev_nodes[spur_idx]
            root_nodes = prev_nodes[: spur_idx + 1]
            root_edges = prev_edges[:spur_idx]

            forbidden_nodes = set(root_nodes[:-1])
            forbidden_edges: set[tuple[str, str, str]] = set()
            for a_nodes, a_edges in accepted_paths:
                if len(a_edges) > spur_idx and a_edges[:spur_idx] == root_edges:
                    forbidden_edges.add(a_edges[spur_idx])

            # Non-destructive subgraph view excluding root_nodes[:-1] and forbidden_edges
            spur_view = nx.subgraph_view(
                filtered_graph,
                filter_node=lambda n, fn=forbidden_nodes: n not in fn,
                filter_edge=lambda u, v, k, fe=forbidden_edges: (u, v, k) not in fe,
            )

            spur_edge_path = _search_multidigraph(
                spur_view,
                spur_node,
                destination_node_id,
                algo,
                weight_attr="routing_cost",
            )
            if spur_edge_path is None:
                continue

            total_edges = root_edges + spur_edge_path
            edge_sig = tuple(total_edges)
            if edge_sig in heap_seen or edge_sig in seen_edge_tuples:
                continue

            total_nodes = root_nodes + [v for _u, v, _k in spur_edge_path]
            if len(total_nodes) != len(set(total_nodes)):
                continue  # Ensure loopless simple node path

            total_cost = round(
                sum(float(costs_by_seg[k]["total_cost"]) for _u, _v, k in total_edges), 2
            )
            total_dist = round(
                sum(float(segment_lengths[k]) for _u, _v, k in total_edges), 2
            )
            heap_seen.add(edge_sig)
            heapq.heappush(
                candidate_heap,
                (total_cost, total_dist, edge_sig, total_nodes, total_edges),
            )

        if not candidate_heap:
            break

        cand_cost, _cand_dist, cand_sig, cand_nodes, cand_edges = heapq.heappop(candidate_heap)
        candidates_examined += 1
        seen_edge_tuples.add(cand_sig)
        accepted_paths.append((cand_nodes, cand_edges))

        if (
            div_cfg.max_detour_factor is not None
            and primary_cost > 0.0
            and cand_cost > primary_cost * div_cfg.max_detour_factor
        ):
            filtered_detour += 1
            continue

        cand_seg_ids = [k for _u, _v, k in cand_edges]
        # Check diversity against primary AND all already-selected alternatives
        reference_sets = [list(primary_route["segment_ids"])] + [
            alt["segment_ids"] for alt in selected_alternatives
        ]
        overlaps = [
            compute_route_overlap(cand_seg_ids, ref_segs, segment_lengths)
            for ref_segs in reference_sets
        ]
        worst_overlap = max(overlaps, key=lambda o: o["overlap_ratio"])
        if worst_overlap["overlap_ratio"] > div_cfg.max_overlap_ratio:
            rejected_overlap += 1
            continue

        # Compute overlap directly against primary for reporting
        prim_overlap = overlaps[0]
        payload = _assemble_candidate_payload(
            filtered_graph,
            cand_edges,
            origin_node_id,
            veh_cat=veh_cat,
            parsed_policy=parsed_policy,
            decisions=decisions,
            costs_by_seg=costs_by_seg,
            provenance=road_graph.provenance,
        )
        payload["shared_length_m"] = prim_overlap["shared_length_m"]
        payload["overlap_ratio"] = prim_overlap["overlap_ratio"]
        payload["diversity_score"] = prim_overlap["diversity_score"]
        selected_alternatives.append(payload)

    ranked_alternatives = rank_and_enrich_alternatives(
        primary_route=primary_route,
        candidates=selected_alternatives,
        segment_names=segment_names,
    )

    limited_reason: str | None = None
    if len(ranked_alternatives) < target_alt_count:
        if search_limit_reached:
            limited_reason = (
                f"Candidate search limit ({div_cfg.max_candidates}) reached; "
                f"{len(ranked_alternatives)} distinct alternative(s) met diversity threshold."
            )
        else:
            limited_reason = (
                f"Exhausted available loopless paths; only {len(ranked_alternatives)} "
                f"alternative(s) satisfied the max overlap ratio ({div_cfg.max_overlap_ratio:.2f})."
            )

    return {
        "primary_route": primary_route,
        "alternatives": ranked_alternatives,
        "search_metadata": {
            "requested_alternatives": target_alt_count,
            "returned_alternatives": len(ranked_alternatives),
            "candidates_examined": candidates_examined,
            "search_limit_reached": search_limit_reached,
            "rejected_overlap_count": rejected_overlap,
            "filtered_detour_count": filtered_detour,
            "max_overlap_ratio": div_cfg.max_overlap_ratio,
            "limited_diversity_reason": limited_reason,
        },
    }
