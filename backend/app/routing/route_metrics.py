"""Route-level physical statistics and uncertainty flag extraction.

Important:
- Missing widths remain excluded from width stats (never treated as 0 m).
- No travel times, arrival predictions, or fabricated confidence scores are
  produced in this module.
- Distance (``total_distance_m``) is kept separate from ``routing_cost`` so
  future vehicle-aware penalties can layer cleanly without changing metrics.
"""

from __future__ import annotations

from collections import Counter
from typing import Any, Sequence


def compute_route_metrics(
    directed_edges: Sequence[dict[str, Any]],
) -> dict[str, Any]:
    """Compute physical attributes and distributions for a traversed edge list."""
    if not directed_edges:
        return {
            "total_distance_m": 0.0,
            "total_distance_km": 0.0,
            "routing_cost": 0.0,
            "segment_count": 0,
            "junction_count": 0,
            "min_known_width_m": None,
            "max_known_width_m": None,
            "weighted_avg_known_width_m": None,
            "surface_distribution": {},
            "road_type_distribution": {},
            "bridge_count": 0,
            "waterlogging_prone_count": 0,
            "unknown_condition_count": 0,
            "restriction_reasons": [],
            "uncertainty_flags": [],
        }

    total_dist_m = 0.0
    width_values: list[float] = []
    width_weighted_sum = 0.0
    width_weight_total = 0.0
    surface_counter: Counter[str] = Counter()
    road_type_counter: Counter[str] = Counter()
    bridge_count = 0
    waterlogging_prone_count = 0
    unknown_condition_count = 0
    uncertainty_flags: list[str] = []

    for edge in directed_edges:
        seg_id = str(edge.get("segment_id", ""))
        length_m = float(edge.get("length_m", 0.0))
        total_dist_m += length_m

        width_m = edge.get("width_m")
        if width_m is not None:
            w = float(width_m)
            width_values.append(w)
            width_weighted_sum += w * length_m
            width_weight_total += length_m
        else:
            uncertainty_flags.append(f"missing_width:{seg_id}")

        surface_counter[str(edge.get("surface") or "unknown")] += 1
        road_type_counter[str(edge.get("road_type") or "unknown")] += 1

        if edge.get("is_bridge"):
            bridge_count += 1
        if edge.get("waterlogging_prone"):
            waterlogging_prone_count += 1

        condition = str(edge.get("condition") or "unknown")
        if condition == "unknown":
            unknown_condition_count += 1
            uncertainty_flags.append(f"unknown_condition:{seg_id}")

    rounded_dist_m = round(total_dist_m, 2)
    return {
        "total_distance_m": rounded_dist_m,
        "total_distance_km": round(rounded_dist_m / 1000.0, 4),
        # Phase 3 uses pure distance-only routing cost.
        "routing_cost": rounded_dist_m,
        "segment_count": len(directed_edges),
        "junction_count": len(directed_edges) + 1,
        "min_known_width_m": round(min(width_values), 2) if width_values else None,
        "max_known_width_m": round(max(width_values), 2) if width_values else None,
        "weighted_avg_known_width_m": (
            round(width_weighted_sum / width_weight_total, 2)
            if width_weight_total > 0
            else None
        ),
        "surface_distribution": dict(sorted(surface_counter.items())),
        "road_type_distribution": dict(sorted(road_type_counter.items())),
        "bridge_count": bridge_count,
        "waterlogging_prone_count": waterlogging_prone_count,
        "unknown_condition_count": unknown_condition_count,
        "restriction_reasons": [],
        "uncertainty_flags": uncertainty_flags,
    }
