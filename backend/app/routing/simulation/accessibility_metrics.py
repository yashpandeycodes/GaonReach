"""Village-wide accessibility metrics with zero-denominator safety."""

from __future__ import annotations

from typing import Any, Mapping


def _pct(num: int, den: int) -> float | None:
    if den <= 0:
        return None
    return round((num / den) * 100.0, 2)


def compute_accessibility_metrics(
    *,
    baseline_reach: Mapping[str, Any],
    simulated_reach: Mapping[str, Any],
    total_residential: int,
    total_facilities: int,
    total_physical_segments: int,
    restricted_physical_segments: int,
    baseline_distance_m: float | None,
    simulated_distance_m: float | None,
) -> dict[str, Any]:
    """Compute residential, facility, overall destination, and route distance metrics."""
    base_res = len(baseline_reach["reachable_residential_ids"])
    sim_res = len(simulated_reach["reachable_residential_ids"])
    base_fac = len(baseline_reach["reachable_facility_ids"])
    sim_fac = len(simulated_reach["reachable_facility_ids"])

    total_dest = total_residential + total_facilities
    base_dest = base_res + base_fac
    sim_dest = sim_res + sim_fac

    base_overall_pct = _pct(base_dest, total_dest)
    sim_overall_pct = _pct(sim_dest, total_dest)
    pct_point_change = (
        round(sim_overall_pct - base_overall_pct, 2)
        if base_overall_pct is not None and sim_overall_pct is not None
        else None
    )

    add_dist: float | None = None
    dist_inc_pct: float | None = None
    if baseline_distance_m is not None and simulated_distance_m is not None:
        add_dist = round(simulated_distance_m - baseline_distance_m, 2)
        if baseline_distance_m > 0.0:
            dist_inc_pct = round((add_dist / baseline_distance_m) * 100.0, 2)

    return {
        "baseline_residential_accessibility_pct": _pct(base_res, total_residential),
        "simulated_residential_accessibility_pct": _pct(sim_res, total_residential),
        "baseline_facility_accessibility_pct": _pct(base_fac, total_facilities),
        "simulated_facility_accessibility_pct": _pct(sim_fac, total_facilities),
        "baseline_overall_destination_accessibility_pct": base_overall_pct,
        "simulated_overall_destination_accessibility_pct": sim_overall_pct,
        "accessibility_change_percentage_points": pct_point_change,
        "overall_destination_categories": ["residential_access", "essential_facilities"],
        "newly_isolated_residential_count": max(0, base_res - sim_res),
        "newly_inaccessible_facility_count": max(0, base_fac - sim_fac),
        "physical_road_restriction_pct": _pct(
            restricted_physical_segments, total_physical_segments
        ),
        "additional_distance_m": add_dist,
        "distance_increase_pct": dist_inc_pct,
    }
