"""Deterministic, graph-grounded route explanation generator (no LLM)."""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from .constraint_engine import ConstraintClassification, SegmentConstraintDecision
from .routing_policy import RoutingPolicy
from .vehicle_profiles import VehicleProfile


def build_vehicle_route_explanation(
    *,
    profile: VehicleProfile,
    policy: RoutingPolicy,
    vehicle_route: Mapping[str, Any],
    reference_route: Mapping[str, Any] | None,
    decisions: Mapping[str, SegmentConstraintDecision],
    cost_breakdowns: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    """Generate machine-readable reasons and human-readable explanation text.

    Carefully distinguishes:
    - Restrictions that directly affected the shortest reference route.
    - Penaltied/uncertain segments along the selected route.
    - Other graph-wide exclusions that did not lie on the shortest reference route.
    """
    status = vehicle_route.get("status")
    vehicle_name = profile.vehicle_category.value

    if status == "same_location":
        return {
            "summary": f"Origin and destination are identical ({vehicle_route.get('origin_node_id')}); zero distance.",
            "avoided_on_reference_route": [],
            "selected_route_penalties": [],
            "other_excluded_segments_count": sum(
                1 for d in decisions.values() if not d.is_traversable
            ),
            "machine_reasons": [],
        }

    ref_segments = set(reference_route.get("segment_ids", [])) if reference_route else set()
    avoided_on_ref = [
        {
            "segment_id": sid,
            "reason_codes": [c.value for c in decisions[sid].reason_codes],
            "explanations": list(decisions[sid].explanations),
        }
        for sid in sorted(ref_segments)
        if sid in decisions and not decisions[sid].is_traversable
    ]

    all_excluded = [
        sid for sid, d in sorted(decisions.items()) if not d.is_traversable
    ]
    other_excluded_count = max(0, len(all_excluded) - len(avoided_on_ref))

    if status != "route_found":
        no_route_reason = str(vehicle_route.get("no_route_reason", "disconnected_network"))
        if avoided_on_ref:
            detail = "; ".join(
                exp for item in avoided_on_ref for exp in item["explanations"]
            )
            summary = (
                f"No supported {vehicle_name} route exists under '{policy.value}'. "
                f"Reference route is blocked by: {detail}"
            )
        elif no_route_reason == "insufficient_evidence":
            summary = (
                f"No {vehicle_name} route meets '{policy.value}' evidence requirements; "
                "all candidate paths contain unverified, stale, or conflicting segments."
            )
        elif no_route_reason == "vehicle_unsuitable":
            summary = (
                f"No supported {vehicle_name} route exists under current vehicle "
                f"clearance/constraint rules ({len(all_excluded)} segment(s) excluded)."
            )
        else:
            summary = str(
                vehicle_route.get("explanation")
                or f"Destination is unreachable for {vehicle_name}."
            )
        return {
            "summary": summary,
            "avoided_on_reference_route": avoided_on_ref,
            "selected_route_penalties": [],
            "other_excluded_segments_count": other_excluded_count,
            "machine_reasons": sorted(
                {
                    code
                    for item in avoided_on_ref
                    for code in item["reason_codes"]
                }
            ),
        }

    # Route found
    veh_dist = float(vehicle_route["total_distance_m"])
    veh_cost = float(vehicle_route["routing_cost"])
    veh_segs = list(vehicle_route["segment_ids"])
    ref_dist = (
        float(reference_route["total_distance_m"])
        if reference_route and reference_route.get("status") == "route_found"
        else None
    )

    penalty_items = [
        b
        for b in cost_breakdowns
        if (
            b["condition_penalty_m"]
            + b["surface_penalty_m"]
            + b["uncertainty_penalty_m"]
            + b["freshness_penalty_m"]
        )
        > 0.0
    ]

    parts: list[str] = []
    if avoided_on_ref and ref_dist is not None:
        avoided_desc = "; ".join(
            exp for item in avoided_on_ref for exp in item["explanations"]
        )
        diff = round(veh_dist - ref_dist, 2)
        parts.append(
            f"Shortest reference route ({ref_dist:.2f} m) was not used because: {avoided_desc}. "
            f"Selected {vehicle_name} route ({veh_dist:.2f} m, {len(veh_segs)} segments) "
            f"adds {diff:+.2f} m."
        )
    elif ref_dist is not None and veh_segs != list(reference_route.get("segment_ids", [])):
        diff = round(veh_dist - ref_dist, 2)
        parts.append(
            f"Avoided higher-penalty segments on the shortest reference route ({ref_dist:.2f} m); "
            f"selected {vehicle_name} route ({veh_dist:.2f} m, cost {veh_cost:.2f}) "
            f"adds {diff:+.2f} m."
        )
    else:
        parts.append(
            f"Selected {vehicle_name} route ({veh_dist:.2f} m across {len(veh_segs)} segments, "
            f"cost {veh_cost:.2f}) under '{policy.value}'."
        )

    if penalty_items:
        pen_segs = ", ".join(str(p["segment_id"]) for p in penalty_items)
        parts.append(f"Condition/surface/uncertainty penalties applied on: {pen_segs}.")

    caution_count = sum(
        1
        for sid in veh_segs
        if sid in decisions
        and decisions[sid].classification == ConstraintClassification.ELIGIBLE_WITH_CAUTION
    )
    if caution_count > 0:
        parts.append(f"{caution_count} traversed segment(s) carry caution or uncertainty flags.")

    return {
        "summary": " ".join(parts),
        "avoided_on_reference_route": avoided_on_ref,
        "selected_route_penalties": penalty_items,
        "other_excluded_segments_count": other_excluded_count,
        "machine_reasons": sorted(
            {code for item in avoided_on_ref for code in item["reason_codes"]}
        ),
    }
