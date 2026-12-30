"""Village-wide baseline vs. simulated reachability, facility impact, and isolated clusters."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Mapping, Sequence

import networkx as nx

from ..access_boundary import detect_access_boundary
from ..alternatives import _build_filtered_cost_graph
from ..constants import VehicleCategory
from ..graph_builder import VillageRoadGraph
from ..interfaces import VehicleSuitabilityAssessment
from ..reachability import analyze_reachability
from ..routing_policy import CostWeightsConfig, RoutingPolicy
from ..vehicle_profiles import VehicleProfile


def compute_village_network_impact(
    road_graph: VillageRoadGraph,
    *,
    origin_node_id: str,
    profile: VehicleProfile,
    policy: RoutingPolicy,
    assessments: Sequence[VehicleSuitabilityAssessment | Mapping[str, Any]] | None,
    scenario_overrides: Mapping[str, Mapping[str, Any]],
    facility_features: Sequence[Mapping[str, Any]],
    residential_features: Sequence[Mapping[str, Any]],
    handover_candidates: Sequence[Mapping[str, Any]],
    reference_time: datetime | None,
) -> dict[str, Any]:
    """Single-source baseline vs. simulated accessibility across all village destinations."""
    fac_node_map = {
        str(f["properties"]["id"]): str(f["properties"]["access_node_id"])
        for f in facility_features
    }
    res_node_map = {
        str(f["properties"]["id"]): str(f["properties"]["node_id"])
        for f in residential_features
    }

    baseline_reach = analyze_reachability(
        road_graph,
        origin_node_id,
        vehicle=profile.vehicle_category,
        assessments=assessments,
        policy=policy,
        excluded_segment_ids=(),
        scenario_overrides=None,
        reference_time=reference_time,
        vehicle_profile=profile,
        facility_node_map=fac_node_map,
        residential_id_map=res_node_map,
    )
    simulated_reach = analyze_reachability(
        road_graph,
        origin_node_id,
        vehicle=profile.vehicle_category,
        assessments=assessments,
        policy=policy,
        excluded_segment_ids=(),
        scenario_overrides=scenario_overrides,
        reference_time=reference_time,
        vehicle_profile=profile,
        facility_node_map=fac_node_map,
        residential_id_map=res_node_map,
    )

    base_nodes = set(baseline_reach["reachable_node_ids"])
    sim_nodes = set(simulated_reach["reachable_node_ids"])

    newly_isolated_res = sorted(
        set(baseline_reach["reachable_residential_ids"])
        - set(simulated_reach["reachable_residential_ids"])
    )
    newly_inaccessible_fac = sorted(
        set(baseline_reach["reachable_facility_ids"])
        - set(simulated_reach["reachable_facility_ids"])
    )
    newly_isolated_nodes = sorted(base_nodes - sim_nodes)

    # Handover candidate reachability
    base_hp = sorted(
        str(c["candidate_id"])
        for c in handover_candidates
        if str(c.get("node_id")) in base_nodes
    )
    sim_hp = sorted(
        str(c["candidate_id"])
        for c in handover_candidates
        if str(c.get("node_id")) in sim_nodes
    )

    # Single-source shortest path lengths on baseline & simulated filtered graphs
    base_g, _, _ = _build_filtered_cost_graph(
        road_graph,
        profile=profile,
        policy=policy,
        assessments=assessments,
        explicit_closures=(),
        scenario_map={},
        reference_time=reference_time,
        weights=CostWeightsConfig(),
    )
    sim_g, _, _ = _build_filtered_cost_graph(
        road_graph,
        profile=profile,
        policy=policy,
        assessments=assessments,
        explicit_closures=(),
        scenario_map=scenario_overrides,
        reference_time=reference_time,
        weights=CostWeightsConfig(),
    )
    base_dists = nx.single_source_dijkstra_path_length(
        base_g, origin_node_id, weight="length_m"
    )
    sim_dists = nx.single_source_dijkstra_path_length(
        sim_g, origin_node_id, weight="length_m"
    )

    facility_impact: list[dict[str, Any]] = []
    for feat in facility_features:
        props = feat["properties"]
        fid = str(props["id"])
        nid = str(props["access_node_id"])
        b_ok = nid in base_nodes
        s_ok = nid in sim_nodes
        b_d = round(float(base_dists[nid]), 2) if b_ok and nid in base_dists else None
        s_d = round(float(sim_dists[nid]), 2) if s_ok and nid in sim_dists else None
        facility_impact.append(
            {
                "facility_id": fid,
                "name": str(props["name"]),
                "category": str(props["category"]),
                "access_node_id": nid,
                "baseline_reachable": b_ok,
                "simulated_reachable": s_ok,
                "newly_inaccessible": b_ok and not s_ok,
                "baseline_distance_m": b_d,
                "simulated_distance_m": s_d,
                "distance_change_m": (
                    round(s_d - b_d, 2) if b_d is not None and s_d is not None else None
                ),
            }
        )

    # Group newly isolated nodes into connected components on the baseline graph
    isolated_clusters: list[dict[str, Any]] = []
    if newly_isolated_nodes:
        sub = road_graph.graph.subgraph(newly_isolated_nodes).to_undirected(as_view=True)
        for idx, comp in enumerate(nx.connected_components(sub), start=1):
            comp_nodes = sorted(comp)
            comp_set = set(comp_nodes)
            res_ids = sorted(
                fid for fid, nid in res_node_map.items() if nid in comp_set
            )
            fac_ids = sorted(
                fid for fid, nid in fac_node_map.items() if nid in comp_set
            )
            rep_node = comp_nodes[0]
            boundary = detect_access_boundary(
                road_graph,
                origin_node_id,
                rep_node,
                vehicle=profile.vehicle_category,
                assessments=assessments,
                policy=policy,
                scenario_overrides=scenario_overrides,
                reference_time=reference_time,
                vehicle_profile=profile,
            )
            isolated_clusters.append(
                {
                    "cluster_id": f"ISO-{idx:03d}",
                    "node_ids": comp_nodes,
                    "residential_ids": res_ids,
                    "facility_ids": fac_ids,
                    "boundary_segment_ids": sorted(
                        {b["restricted_segment_id"] for b in boundary["boundary_edges"]}
                    ),
                }
            )

    return {
        "baseline_reachability": baseline_reach,
        "simulated_reachability": simulated_reach,
        "newly_isolated_node_ids": newly_isolated_nodes,
        "newly_isolated_residential_ids": newly_isolated_res,
        "newly_inaccessible_facility_ids": newly_inaccessible_fac,
        "baseline_reachable_handover_ids": base_hp,
        "simulated_reachable_handover_ids": sim_hp,
        "facility_impact": facility_impact,
        "isolated_clusters": isolated_clusters,
    }
