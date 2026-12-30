"""Transparent, length-scaled distance-equivalent edge cost model.

All penalties are:
- Non-negative and finite.
- Scaled by ``length_m / 100.0`` so splitting a road never inflates flat costs.
- Strictly additive on top of ``length_m`` (preserving ``total_cost >= length_m``
  so Phase 3's geodesic A* heuristic remains admissible).
- Free of double-counting: condition penalties are applied once from the
  effective condition, and caution assessments add penalty only when not already
  captured by an adverse condition.
"""

from __future__ import annotations

from typing import Any, Mapping

from .constants import RoadCondition
from .routing_policy import CostWeightsConfig, RoutingPolicy
from .suitability_adapter import NormalizedSuitability


def compute_edge_cost_breakdown(
    segment: Mapping[str, Any],
    *,
    policy: RoutingPolicy,
    weights: CostWeightsConfig,
    assessment: NormalizedSuitability | None = None,
    scenario_override: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Compute distance-equivalent routing cost and per-factor breakdown."""
    seg_id = str(segment["segment_id"])
    distance_m = float(segment["length_m"])

    if policy == RoutingPolicy.SHORTEST_DISTANCE:
        return {
            "segment_id": seg_id,
            "distance_m": round(distance_m, 2),
            "condition_penalty_m": 0.0,
            "surface_penalty_m": 0.0,
            "uncertainty_penalty_m": 0.0,
            "freshness_penalty_m": 0.0,
            "total_cost": round(distance_m, 2),
        }

    scale = distance_m / 100.0

    # Effective condition (scenario > assessment > segment)
    eff_condition = str(segment.get("condition") or RoadCondition.UNKNOWN.value).lower()
    if assessment and assessment.condition != RoadCondition.UNKNOWN:
        eff_condition = assessment.condition.value
    if scenario_override and scenario_override.get("condition"):
        eff_condition = str(scenario_override["condition"]).lower()

    cond_rate = weights.condition_penalties_per_100m.get(eff_condition, 0.0)
    # Apply caution assessment rate only if condition didn't already carry a condition penalty
    if cond_rate == 0.0 and assessment and assessment.status == "caution":
        cond_rate = weights.caution_assessment_penalty_per_100m
    condition_penalty_m = round(cond_rate * scale, 2)

    surface = str(segment.get("surface") or "unknown").lower()
    surface_rate = weights.surface_penalties_per_100m.get(surface, 0.0)
    surface_penalty_m = round(surface_rate * scale, 2)

    # Uncertainty penalty: only for conflicting evidence or explicitly disputed status;
    # missing data is NOT penalized as a verified defect, only flagged.
    uncertainty_penalty_m = 0.0
    if assessment and assessment.has_conflict:
        uncertainty_penalty_m = round(weights.conflict_penalty_per_100m * scale, 2)
    elif eff_condition != RoadCondition.UNKNOWN.value and (
        segment.get("width_m") is None and assessment is None
    ):
        uncertainty_penalty_m = round(weights.uncertainty_penalty_per_100m * scale, 2)

    freshness_penalty_m = 0.0
    if assessment:
        if assessment.freshness_status == "stale" or assessment.evidence_status == "stale":
            freshness_penalty_m = round(weights.stale_freshness_penalty_per_100m * scale, 2)
        elif assessment.freshness_status == "aging":
            freshness_penalty_m = round(weights.aging_freshness_penalty_per_100m * scale, 2)

    total_cost = round(
        distance_m
        + condition_penalty_m
        + surface_penalty_m
        + uncertainty_penalty_m
        + freshness_penalty_m,
        2,
    )

    return {
        "segment_id": seg_id,
        "distance_m": round(distance_m, 2),
        "condition_penalty_m": condition_penalty_m,
        "surface_penalty_m": surface_penalty_m,
        "uncertainty_penalty_m": uncertainty_penalty_m,
        "freshness_penalty_m": freshness_penalty_m,
        "total_cost": total_cost,
    }
