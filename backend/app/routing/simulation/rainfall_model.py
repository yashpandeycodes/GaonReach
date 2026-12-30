"""Deterministic synthetic road-condition transition engine."""

from __future__ import annotations

from typing import Any, Mapping

from ..constants import RoadCondition
from .models import RoadVulnerabilityResult, TemporarySegmentState

STATE_SEVERITY_ORDER: dict[TemporarySegmentState, int] = {
    TemporarySegmentState.UNAFFECTED: 0,
    TemporarySegmentState.INSUFFICIENT_INFORMATION: 1,
    TemporarySegmentState.CAUTION: 2,
    TemporarySegmentState.DEGRADED: 3,
    TemporarySegmentState.WATERLOGGING: 4,
    TemporarySegmentState.RESTRICTED: 5,
    TemporarySegmentState.CLOSED: 6,
}


def evaluate_condition_transition(
    segment: Mapping[str, Any],
    *,
    vulnerability: RoadVulnerabilityResult,
    rainfall_intensity: float,
    thresholds: Mapping[str, float],
    explicit_override: Mapping[str, Any] | None = None,
    is_custom_closed: bool = False,
) -> dict[str, Any]:
    """Determine temporary scenario state and routing override for a segment.

    Guarantees:
    - Normal scenario (intensity == 0, no overrides) preserves baseline.
    - Confirmed closures stay closed.
    - Explicit closures override penalties.
    - Increasing intensity is monotonically non-improving on individual segments.
    - Unknown baseline conditions stay flagged as insufficient_information when unaffected.
    """
    seg_id = str(segment["segment_id"])
    orig_cond = str(segment.get("condition") or "unknown").lower()
    is_confirmed_closed = bool(segment.get("is_closed_confirmed", False))

    if is_confirmed_closed or is_custom_closed:
        return {
            "segment_id": seg_id,
            "original_condition": orig_cond,
            "simulated_condition": RoadCondition.OBSTRUCTION.value,
            "temporary_state": TemporarySegmentState.CLOSED.value,
            "closed": True,
            "vulnerability_index": vulnerability.vulnerability_index,
            "impact_index": vulnerability.scenario_impact_index,
            "contributing_factors": list(vulnerability.contributing_factors),
            "restriction_reason": (
                "Confirmed road closure"
                if is_confirmed_closed
                else "Custom temporary road closure"
            ),
            "is_simulated": not is_confirmed_closed,
        }

    # Explicit scenario override (from scenario JSON or custom override)
    if explicit_override is not None:
        ov_closed = bool(explicit_override.get("closed", False))
        ov_cond = str(explicit_override.get("condition") or orig_cond).lower()
        if ov_closed:
            state = TemporarySegmentState.CLOSED
        elif ov_cond == RoadCondition.WATERLOGGING.value:
            state = TemporarySegmentState.WATERLOGGING
        elif ov_cond == RoadCondition.OBSTRUCTION.value:
            state = TemporarySegmentState.RESTRICTED
        elif ov_cond in {RoadCondition.DAMAGED.value, RoadCondition.MUDDY.value}:
            state = TemporarySegmentState.DEGRADED
        elif ov_cond == RoadCondition.POTHOLES.value:
            state = TemporarySegmentState.CAUTION
        else:
            state = TemporarySegmentState.UNAFFECTED

        return {
            "segment_id": seg_id,
            "original_condition": orig_cond,
            "simulated_condition": ov_cond,
            "temporary_state": state.value,
            "closed": ov_closed,
            "vulnerability_index": vulnerability.vulnerability_index,
            "impact_index": vulnerability.scenario_impact_index,
            "contributing_factors": list(vulnerability.contributing_factors),
            "restriction_reason": str(
                explicit_override.get("reason")
                or f"Scenario override ({ov_cond})"
            ),
            "is_simulated": True,
        }

    # Dynamic intensity-based transition (only when rainfall_intensity > 0)
    impact = vulnerability.scenario_impact_index
    if rainfall_intensity <= 0.0:
        if orig_cond == RoadCondition.UNKNOWN.value:
            state = TemporarySegmentState.INSUFFICIENT_INFORMATION
        else:
            state = TemporarySegmentState.UNAFFECTED
        return {
            "segment_id": seg_id,
            "original_condition": orig_cond,
            "simulated_condition": orig_cond,
            "temporary_state": state.value,
            "closed": False,
            "vulnerability_index": vulnerability.vulnerability_index,
            "impact_index": impact,
            "contributing_factors": list(vulnerability.contributing_factors),
            "restriction_reason": None,
            "is_simulated": False,
        }

    closed_min = float(thresholds.get("closed_impact_min", 80.0))
    restricted_min = float(thresholds.get("restricted_impact_min", 65.0))
    wl_min = float(thresholds.get("waterlogging_impact_min", 50.0))
    degraded_min = float(thresholds.get("degraded_impact_min", 38.0))
    caution_min = float(thresholds.get("caution_impact_min", 20.0))

    closed = False
    sim_cond = orig_cond
    reason: str | None = None

    if impact >= closed_min:
        state = TemporarySegmentState.CLOSED
        closed = True
        sim_cond = (
            RoadCondition.WATERLOGGING.value
            if segment.get("waterlogging_prone")
            else RoadCondition.DAMAGED.value
        )
        reason = (
            f"Simulated closure (impact {impact:.1f} >= {closed_min:.0f}): "
            + (", ".join(vulnerability.contributing_factors) or "high vulnerability")
        )
    elif impact >= restricted_min:
        state = TemporarySegmentState.RESTRICTED
        closed = True
        sim_cond = (
            RoadCondition.WATERLOGGING.value
            if segment.get("waterlogging_prone")
            else RoadCondition.MUDDY.value
        )
        reason = (
            f"Simulated restriction (impact {impact:.1f} >= {restricted_min:.0f}): "
            + (", ".join(vulnerability.contributing_factors) or "elevated vulnerability")
        )
    elif impact >= wl_min and segment.get("waterlogging_prone"):
        state = TemporarySegmentState.WATERLOGGING
        sim_cond = RoadCondition.WATERLOGGING.value
        reason = (
            f"Simulated waterlogging (impact {impact:.1f} >= {wl_min:.0f}): "
            + (", ".join(vulnerability.contributing_factors) or "waterlogging-prone")
        )
    elif impact >= degraded_min:
        state = TemporarySegmentState.DEGRADED
        if orig_cond in {"normal", "unknown", "potholes"}:
            sim_cond = (
                RoadCondition.MUDDY.value
                if str(segment.get("surface", "")).lower() in {"dirt", "gravel"}
                else RoadCondition.DAMAGED.value
            )
        reason = (
            f"Simulated surface degradation (impact {impact:.1f} >= {degraded_min:.0f}): "
            + (", ".join(vulnerability.contributing_factors) or "moderate vulnerability")
        )
    elif impact >= caution_min:
        state = TemporarySegmentState.CAUTION
        if orig_cond == "normal":
            sim_cond = RoadCondition.POTHOLES.value
        reason = (
            f"Simulated caution (impact {impact:.1f} >= {caution_min:.0f}): "
            + (", ".join(vulnerability.contributing_factors) or "mild vulnerability")
        )
    else:
        state = (
            TemporarySegmentState.INSUFFICIENT_INFORMATION
            if orig_cond == RoadCondition.UNKNOWN.value
            else TemporarySegmentState.UNAFFECTED
        )

    return {
        "segment_id": seg_id,
        "original_condition": orig_cond,
        "simulated_condition": sim_cond,
        "temporary_state": state.value,
        "closed": closed,
        "vulnerability_index": vulnerability.vulnerability_index,
        "impact_index": impact,
        "contributing_factors": list(vulnerability.contributing_factors),
        "restriction_reason": reason,
        "is_simulated": state
        not in {
            TemporarySegmentState.UNAFFECTED,
            TemporarySegmentState.INSUFFICIENT_INFORMATION,
        },
    }
