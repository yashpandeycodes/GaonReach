"""Frontend-ready GeoJSON and RouteOverlayItem export builders."""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from ..graph_builder import VillageRoadGraph
from ..route_serialization import to_frontend_route_overlay


def build_simulation_map_overlays(
    road_graph: VillageRoadGraph,
    *,
    scenario_id: str,
    baseline_route: Mapping[str, Any],
    simulated_route: Mapping[str, Any],
    baseline_alternatives: Sequence[Mapping[str, Any]],
    simulated_alternatives: Sequence[Mapping[str, Any]],
    segment_states: Mapping[str, Mapping[str, Any]],
    network_impact: Mapping[str, Any] | None,
    handover: Mapping[str, Any] | None,
    facility_features: Sequence[Mapping[str, Any]],
    residential_features: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    """Assemble GeoJSON FeatureCollections and RouteOverlayItem lists."""
    route_overlays: list[dict[str, Any]] = []
    base_ov = to_frontend_route_overlay(
        baseline_route,
        route_id="sim_baseline_primary",
        label="Baseline route",
        role="reference",
        is_simulated=False,
    )
    if base_ov:
        route_overlays.append(base_ov)

    sim_ov = to_frontend_route_overlay(
        simulated_route,
        route_id="sim_scenario_primary",
        label="Simulated route",
        role="primary",
        is_simulated=True,
    )
    if sim_ov:
        route_overlays.append(sim_ov)

    for alt in simulated_alternatives:
        aov = to_frontend_route_overlay(
            alt,
            route_id=f"sim_{alt['route_id']}",
            label=f"Simulated {alt['label']}",
            role="alternative",
            is_simulated=True,
        )
        if aov:
            route_overlays.append(aov)

    affected_features: list[dict[str, Any]] = []
    for seg in road_graph.get_physical_segments():
        sid = str(seg["segment_id"])
        st = segment_states.get(sid)
        if not st or (not st.get("is_simulated") and not st.get("closed")):
            continue
        affected_features.append(
            {
                "type": "Feature",
                "geometry": {
                    "type": "LineString",
                    "coordinates": seg["geometry_coords"],
                },
                "properties": {
                    "segment_id": sid,
                    "name": seg.get("name", sid),
                    "original_condition": st["original_condition"],
                    "simulated_condition": st["simulated_condition"],
                    "temporary_state": st["temporary_state"],
                    "closed": st["closed"],
                    "vulnerability_index": st["vulnerability_index"],
                    "impact_index": st["impact_index"],
                    "restriction_reason": st["restriction_reason"],
                    "is_simulated": True,
                    "scenario_id": scenario_id,
                },
            }
        )

    iso_res_set = set(
        (network_impact or {}).get("newly_isolated_residential_ids", [])
    )
    iso_fac_set = set(
        (network_impact or {}).get("newly_inaccessible_facility_ids", [])
    )

    isolated_res_features = [
        {
            "type": "Feature",
            "geometry": feat["geometry"],
            "properties": {**feat["properties"], "is_simulated": True, "newly_isolated": True},
        }
        for feat in residential_features
        if str(feat["properties"]["id"]) in iso_res_set
    ]
    isolated_fac_features = [
        {
            "type": "Feature",
            "geometry": feat["geometry"],
            "properties": {**feat["properties"], "is_simulated": True, "newly_inaccessible": True},
        }
        for feat in facility_features
        if str(feat["properties"]["id"]) in iso_fac_set
    ]

    handover_marker = None
    if handover and handover.get("handover_candidate"):
        hp = handover["handover_candidate"]
        handover_marker = {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": hp["coordinates"]},
            "properties": {
                "candidate_id": hp["candidate_id"],
                "node_id": hp["node_id"],
                "name": hp["name"],
                "verification_status": hp["verification_status"],
                "remaining_network_distance_m": hp["remaining_network_distance_m"],
                "requires_human_confirmation": True,
                "is_simulated": True,
            },
        }

    return {
        "route_overlays": route_overlays,
        "baseline_alternative_count": len(baseline_alternatives),
        "simulated_alternative_count": len(simulated_alternatives),
        "affected_segments_geojson": {
            "type": "FeatureCollection",
            "features": affected_features,
        },
        "isolated_residential_geojson": {
            "type": "FeatureCollection",
            "features": isolated_res_features,
        },
        "isolated_facilities_geojson": {
            "type": "FeatureCollection",
            "features": isolated_fac_features,
        },
        "handover_marker_geojson": handover_marker,
    }
