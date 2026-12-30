"""Comprehensive geometry, topology, referential, and demo validation."""

from __future__ import annotations

from typing import Any

import networkx as nx

from .geometry_utils import (
    compute_linestring_length_m,
    find_unintended_crossings,
    is_valid_wgs84_coord,
    is_within_demo_region,
)


def build_validation_graph(
    nodes_fc: dict[str, Any],
    roads_fc: dict[str, Any],
    *,
    closed_segment_ids: set[str] | None = None,
    excluded_segment_ids: set[str] | None = None,
) -> nx.Graph:
    """Build a temporary undirected NetworkX graph for topology validation.

    This is strictly a Phase 1 validation helper and does not mutate input data.
    """
    closed = closed_segment_ids or set()
    excluded = excluded_segment_ids or set()
    graph = nx.Graph()

    for feat in nodes_fc.get("features", []):
        props = feat["properties"]
        node_id = props["id"]
        graph.add_node(
            node_id,
            coords=tuple(feat["geometry"]["coordinates"]),
            node_type=props.get("node_type"),
            name=props.get("name"),
            is_handover_candidate=bool(props.get("is_handover_candidate", False)),
        )

    for feat in roads_fc.get("features", []):
        props = feat["properties"]
        seg_id = props["id"]
        if seg_id in closed or seg_id in excluded:
            continue
        graph.add_edge(
            props["start_node_id"],
            props["end_node_id"],
            id=seg_id,
            length_m=float(props["length_m"]),
            width_m=props.get("width_m"),
            road_type=props.get("road_type"),
            waterlogging_prone=bool(props.get("waterlogging_prone", False)),
            is_bridge=bool(props.get("is_bridge", False)),
        )

    return graph


def _shortest_path_metrics(
    graph: nx.Graph,
    origin: str,
    destination: str,
) -> dict[str, Any]:
    if not nx.has_path(graph, origin, destination):
        return {"reachable": False, "nodes": [], "segments": [], "length_m": None}
    path_nodes = nx.shortest_path(graph, origin, destination, weight="length_m")
    seg_ids: list[str] = []
    total_len = 0.0
    for u, v in zip(path_nodes[:-1], path_nodes[1:]):
        edge = graph[u][v]
        seg_ids.append(edge["id"])
        total_len += float(edge["length_m"])
    return {
        "reachable": True,
        "nodes": path_nodes,
        "segments": seg_ids,
        "length_m": round(total_len, 2),
    }


def validate_demonstrations(
    nodes_fc: dict[str, Any],
    roads_fc: dict[str, Any],
    facilities_fc: dict[str, Any],
    residential_fc: dict[str, Any],
    scenarios: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Programmatically verify Demonstrations A–F on the actual network graph."""
    base_graph = build_validation_graph(nodes_fc, roads_fc)
    baseline_edge_count = base_graph.number_of_edges()
    baseline_node_count = base_graph.number_of_nodes()

    res_nodes = [f["properties"]["node_id"] for f in residential_fc["features"]]
    fac_nodes = {f["properties"]["id"]: f["properties"]["access_node_id"] for f in facilities_fc["features"]}
    phc_node = fac_nodes["F-001"]
    comm_centre_node = fac_nodes["F-004"]

    # Demo A: Shortest path (uses narrow lane) vs wider-road bypass to Primary Health Centre (F-001)
    narrow_seg_ids = {
        f["properties"]["id"]
        for f in roads_fc["features"]
        if f["properties"]["width_m"] is not None and float(f["properties"]["width_m"]) < 2.5
    }
    demo_a_shortest = _shortest_path_metrics(base_graph, "N-001", phc_node)
    wide_graph = build_validation_graph(nodes_fc, roads_fc, excluded_segment_ids=narrow_seg_ids)
    demo_a_bypass = _shortest_path_metrics(wide_graph, "N-001", phc_node)
    demo_a_uses_narrow = bool(set(demo_a_shortest["segments"]) & narrow_seg_ids)

    # Demo B: Monsoon rerouting (localized_waterlogging closes R-027)
    loc_wl = scenarios["localized_waterlogging"]
    loc_wl_closed = {
        item["segment_id"] for item in loc_wl["affected_segments"] if item.get("closed")
    }
    demo_b_baseline = _shortest_path_metrics(base_graph, "N-001", comm_centre_node)
    wl_graph = build_validation_graph(nodes_fc, roads_fc, closed_segment_ids=loc_wl_closed)
    demo_b_detour = _shortest_path_metrics(wl_graph, "N-001", comm_centre_node)
    demo_b_uses_closed = bool(set(demo_b_baseline["segments"]) & loc_wl_closed)
    demo_b_detour_longer = (
        demo_b_baseline["reachable"]
        and demo_b_detour["reachable"]
        and demo_b_detour["length_m"] > demo_b_baseline["length_m"]
    )

    # Demo C: Critical bridge closure (R-007) disconnects East Canal Cluster
    bc = scenarios["bridge_closure"]
    bc_closed = {
        item["segment_id"] for item in bc["affected_segments"] if item.get("closed")
    }
    bc_graph = build_validation_graph(nodes_fc, roads_fc, closed_segment_ids=bc_closed)
    disconnected_nodes = sorted(
        n for n in base_graph.nodes if not nx.has_path(bc_graph, phc_node, n)
    )
    disconnected_residential = sorted(
        f["properties"]["id"]
        for f in residential_fc["features"]
        if not nx.has_path(bc_graph, phc_node, f["properties"]["node_id"])
    )
    disconnected_facilities = sorted(
        f["properties"]["id"]
        for f in facilities_fc["features"]
        if not nx.has_path(bc_graph, phc_node, f["properties"]["access_node_id"])
    )

    # Demo D: Emergency handover candidate (N-026) remains reachable when R-035 is closed
    rf = scenarios["restricted_final_lane"]
    rf_closed = {
        item["segment_id"] for item in rf["affected_segments"] if item.get("closed")
    }
    rf_graph = build_validation_graph(nodes_fc, roads_fc, closed_segment_ids=rf_closed)
    handover_reachable = nx.has_path(rf_graph, "N-001", "N-026")
    final_dest_isolated = not nx.has_path(rf_graph, "N-001", "N-027")

    # Demo E: Infrastructure prioritisation (different bridges affect different counts)
    bridge_edges = list(nx.bridges(base_graph))
    bridge_impact: list[dict[str, Any]] = []
    for u, v in bridge_edges:
        seg_id = base_graph[u][v]["id"]
        temp_g = build_validation_graph(nodes_fc, roads_fc, closed_segment_ids={seg_id})
        affected_res = sum(
            1 for rn in res_nodes if not nx.has_path(temp_g, "N-001", rn)
        )
        affected_fac = sum(
            1 for fn in fac_nodes.values() if not nx.has_path(temp_g, "N-001", fn)
        )
        bridge_impact.append(
            {
                "segment_id": seg_id,
                "disconnected_residential_count": affected_res,
                "disconnected_facility_count": affected_fac,
            }
        )
    bridge_impact.sort(
        key=lambda item: (
            -(item["disconnected_residential_count"] + item["disconnected_facility_count"]),
            item["segment_id"],
        )
    )

    # Ensure baseline graph was never mutated
    baseline_immutable = (
        base_graph.number_of_edges() == baseline_edge_count
        and base_graph.number_of_nodes() == baseline_node_count
    )

    return {
        "demo_a_narrow_lane_vs_bypass": {
            "origin": "N-001",
            "destination": phc_node,
            "shortest_path": demo_a_shortest,
            "wide_bypass": demo_a_bypass,
            "shortest_uses_narrow_lane": demo_a_uses_narrow,
            "bypass_distance_diff_m": (
                round(demo_a_bypass["length_m"] - demo_a_shortest["length_m"], 2)
                if demo_a_shortest["reachable"] and demo_a_bypass["reachable"]
                else None
            ),
            "passed": bool(
                demo_a_shortest["reachable"]
                and demo_a_bypass["reachable"]
                and demo_a_uses_narrow
                and demo_a_bypass["length_m"] > demo_a_shortest["length_m"]
            ),
        },
        "demo_b_monsoon_rerouting": {
            "origin": "N-001",
            "destination": comm_centre_node,
            "scenario": "localized_waterlogging",
            "closed_segments": sorted(loc_wl_closed),
            "baseline_route": demo_b_baseline,
            "detour_route": demo_b_detour,
            "baseline_uses_closed_segment": demo_b_uses_closed,
            "detour_distance_diff_m": (
                round(demo_b_detour["length_m"] - demo_b_baseline["length_m"], 2)
                if demo_b_baseline["reachable"] and demo_b_detour["reachable"]
                else None
            ),
            "passed": bool(demo_b_uses_closed and demo_b_detour_longer),
        },
        "demo_c_disconnected_cluster": {
            "reference_facility": "F-001",
            "reference_node": phc_node,
            "scenario": "bridge_closure",
            "closed_segments": sorted(bc_closed),
            "disconnected_nodes": disconnected_nodes,
            "disconnected_residential_ids": disconnected_residential,
            "disconnected_facility_ids": disconnected_facilities,
            "passed": bool(len(disconnected_residential) >= 2 and len(disconnected_facilities) >= 1),
        },
        "demo_d_handover_candidate": {
            "origin": "N-001",
            "handover_node": "N-026",
            "destination_node": "N-027",
            "scenario": "restricted_final_lane",
            "closed_segments": sorted(rf_closed),
            "handover_reachable": handover_reachable,
            "final_destination_isolated": final_dest_isolated,
            "passed": bool(handover_reachable and final_dest_isolated),
        },
        "demo_e_infrastructure_prioritisation": {
            "bridge_impacts": bridge_impact,
            "passed": bool(
                len(bridge_impact) >= 2
                and len({b["disconnected_residential_count"] for b in bridge_impact}) >= 2
            ),
        },
        "baseline_graph_immutable": baseline_immutable,
    }


def validate_dataset(
    nodes_fc: dict[str, Any],
    roads_fc: dict[str, Any],
    facilities_fc: dict[str, Any],
    landmarks_fc: dict[str, Any],
    residential_fc: dict[str, Any],
    observations_doc: dict[str, Any],
    scenarios: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Run full geometry, topology, and referential integrity checks."""
    errors: list[str] = []
    warnings: list[str] = []

    node_coords: dict[str, tuple[float, float]] = {}
    for feat in nodes_fc.get("features", []):
        props = feat.get("properties", {})
        nid = props.get("id")
        geom = feat.get("geometry", {})
        if geom.get("type") != "Point":
            errors.append(f"Node {nid}: geometry must be Point.")
            continue
        coords = geom.get("coordinates", [])
        if not is_valid_wgs84_coord(coords):
            errors.append(f"Node {nid}: invalid WGS84 coordinate {coords!r}.")
            continue
        if not is_within_demo_region(coords):
            errors.append(f"Node {nid}: outside demonstration region {coords!r}.")
        if nid in node_coords:
            errors.append(f"Duplicate node ID: {nid}.")
        node_coords[nid] = (round(float(coords[0]), 6), round(float(coords[1]), 6))

    road_ids: set[str] = set()
    edge_pairs: set[frozenset[str]] = set()
    for feat in roads_fc.get("features", []):
        props = feat.get("properties", {})
        rid = props.get("id")
        geom = feat.get("geometry", {})
        if rid in road_ids:
            errors.append(f"Duplicate road ID: {rid}.")
        road_ids.add(rid)

        if geom.get("type") != "LineString":
            errors.append(f"Road {rid}: geometry must be LineString.")
            continue
        coords = geom.get("coordinates", [])
        if len(coords) < 2:
            errors.append(f"Road {rid}: LineString requires >= 2 coordinates.")
            continue
        for pt in coords:
            if not is_valid_wgs84_coord(pt):
                errors.append(f"Road {rid}: invalid coordinate {pt!r}.")
            elif not is_within_demo_region(pt):
                errors.append(f"Road {rid}: coordinate outside demo region {pt!r}.")

        s_id = props.get("start_node_id")
        e_id = props.get("end_node_id")
        if s_id not in node_coords:
            errors.append(f"Road {rid}: dangling start_node_id {s_id}.")
        if e_id not in node_coords:
            errors.append(f"Road {rid}: dangling end_node_id {e_id}.")
        if s_id == e_id:
            errors.append(f"Road {rid}: unintended self-loop on {s_id}.")

        pair = frozenset((s_id, e_id))
        if pair in edge_pairs:
            errors.append(f"Road {rid}: duplicate edge between {s_id} and {e_id}.")
        edge_pairs.add(pair)

        # Endpoint coordinate consistency
        start_pt = (round(float(coords[0][0]), 6), round(float(coords[0][1]), 6))
        end_pt = (round(float(coords[-1][0]), 6), round(float(coords[-1][1]), 6))
        if s_id in node_coords and start_pt != node_coords[s_id]:
            errors.append(f"Road {rid}: start coordinate {start_pt} != node {s_id} {node_coords[s_id]}.")
        if e_id in node_coords and end_pt != node_coords[e_id]:
            errors.append(f"Road {rid}: end coordinate {end_pt} != node {e_id} {node_coords[e_id]}.")

        length_m = props.get("length_m", 0)
        if not isinstance(length_m, (int, float)) or length_m <= 0:
            errors.append(f"Road {rid}: length_m must be > 0, got {length_m!r}.")
        else:
            recomputed = compute_linestring_length_m(coords)
            if abs(float(length_m) - recomputed) > 0.05:
                errors.append(
                    f"Road {rid}: stored length_m ({length_m}) != geodesic ({recomputed})."
                )

        width_m = props.get("width_m")
        if width_m is not None and (not isinstance(width_m, (int, float)) or width_m <= 0):
            errors.append(f"Road {rid}: width_m must be positive or null, got {width_m!r}.")

    # Unintended crossings check
    crossings = find_unintended_crossings(roads_fc.get("features", []))
    for c in crossings:
        errors.append(
            f"Unintended road crossing between {c['segment_a']} and {c['segment_b']} ({c['intersection_type']})."
        )

    # Referential integrity: facilities, landmarks, residential access
    for label, fc, ref_key in (
        ("Facility", facilities_fc, "access_node_id"),
        ("Landmark", landmarks_fc, "node_id"),
        ("Residential", residential_fc, "node_id"),
    ):
        seen: set[str] = set()
        for feat in fc.get("features", []):
            props = feat.get("properties", {})
            fid = props.get("id")
            if fid in seen:
                errors.append(f"Duplicate {label} ID: {fid}.")
            seen.add(fid)
            nid = props.get(ref_key)
            if nid not in node_coords:
                errors.append(f"{label} {fid}: missing referenced node {nid}.")

    # Observations reference valid segments
    obs_ids: set[str] = set()
    for obs in observations_doc.get("observations", []):
        oid = obs.get("observation_id")
        if oid in obs_ids:
            errors.append(f"Duplicate observation ID: {oid}.")
        obs_ids.add(oid)
        sid = obs.get("segment_id")
        if sid not in road_ids:
            errors.append(f"Observation {oid}: unknown segment_id {sid}.")

    # Scenarios reference valid segments
    for sc_name, sc in scenarios.items():
        for aff in sc.get("affected_segments", []):
            sid = aff.get("segment_id")
            if sid not in road_ids:
                errors.append(f"Scenario {sc_name}: unknown segment_id {sid}.")

    # Topology checks using NetworkX
    graph = build_validation_graph(nodes_fc, roads_fc)
    isolated = list(nx.isolates(graph))
    if isolated:
        errors.append(f"Isolated nodes found: {isolated}.")
    component_count = nx.number_connected_components(graph)
    if component_count != 1:
        errors.append(f"Baseline graph must be connected (found {component_count} components).")

    bridges = sorted(graph[u][v]["id"] for u, v in nx.bridges(graph))
    cycle_basis = nx.cycle_basis(graph)

    demo_results = validate_demonstrations(
        nodes_fc, roads_fc, facilities_fc, residential_fc, scenarios
    )
    for key, val in demo_results.items():
        if isinstance(val, dict) and not val.get("passed", True):
            errors.append(f"Demonstration validation failed: {key}.")

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "connected_component_count": component_count,
        "bridge_count": len(bridges),
        "critical_segment_ids": bridges,
        "independent_cycle_count": len(cycle_basis),
        "unintended_crossings": crossings,
        "demonstrations": demo_results,
    }
