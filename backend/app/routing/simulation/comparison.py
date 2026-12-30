"""Before-and-after route comparison and classification for Monsoon Simulator."""

from __future__ import annotations

from typing import Any, Mapping


def compare_baseline_and_simulated_routes(
    *,
    baseline_route: Mapping[str, Any],
    simulated_route: Mapping[str, Any],
) -> dict[str, Any]:
    """Compare baseline vs. simulated routes and emit multi-flag classifications."""
    base_ok = baseline_route.get("status") in {"route_found", "same_location"}
    sim_ok = simulated_route.get("status") in {"route_found", "same_location"}

    base_dist = (
        float(baseline_route["total_distance_m"])
        if base_ok and baseline_route.get("total_distance_m") is not None
        else None
    )
    sim_dist = (
        float(simulated_route["total_distance_m"])
        if sim_ok and simulated_route.get("total_distance_m") is not None
        else None
    )
    base_cost = (
        float(baseline_route["routing_cost"])
        if base_ok and baseline_route.get("routing_cost") is not None
        else None
    )
    sim_cost = (
        float(simulated_route["routing_cost"])
        if sim_ok and simulated_route.get("routing_cost") is not None
        else None
    )

    base_segs = list(baseline_route.get("segment_ids", []))
    sim_segs = list(simulated_route.get("segment_ids", []))
    removed_segs = [s for s in base_segs if s not in sim_segs]
    added_segs = [s for s in sim_segs if s not in base_segs]
    shared_segs = [s for s in base_segs if s in set(sim_segs)]

    add_dist: float | None = None
    inc_pct: float | None = None
    if base_dist is not None and sim_dist is not None:
        add_dist = round(sim_dist - base_dist, 2)
        if base_dist > 0.0:
            inc_pct = round((add_dist / base_dist) * 100.0, 2)

    flags: list[str] = []
    rerouted = False
    access_lost = False

    if not sim_ok:
        no_reason = str(simulated_route.get("no_route_reason", ""))
        if not base_ok:
            flags.append("BASELINE_ALREADY_UNREACHABLE")
        else:
            access_lost = True
            if no_reason == "insufficient_evidence":
                flags.append("INSUFFICIENT_EVIDENCE")
            elif no_reason in {"disconnected_network", "confirmed_closures", "scenario_disconnection"}:
                flags.append("DESTINATION_DISCONNECTED")
            else:
                flags.append("VEHICLE_ACCESS_LOST")
    else:
        if base_segs != sim_segs:
            rerouted = True
            flags.append("ROUTE_CHANGED")
            if add_dist is not None and add_dist > 0.0:
                flags.append("DISTANCE_INCREASED")
        else:
            flags.append("ROUTE_UNCHANGED")
            if base_cost is not None and sim_cost is not None and sim_cost != base_cost:
                flags.append("ROUTE_COST_CHANGED")

    return {
        "classifications": flags,
        "rerouted": rerouted,
        "access_lost": access_lost,
        "baseline_already_unreachable": not base_ok,
        "baseline_distance_m": base_dist,
        "simulated_distance_m": sim_dist,
        "additional_distance_m": add_dist,
        "distance_increase_percent": inc_pct,
        "baseline_routing_cost": base_cost,
        "simulated_routing_cost": sim_cost,
        "removed_segments": removed_segs,
        "added_segments": added_segs,
        "shared_segments": shared_segs,
    }
