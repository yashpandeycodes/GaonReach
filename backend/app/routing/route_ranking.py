"""Deterministic alternative route ranking, metrics, and explanations."""

from __future__ import annotations

from typing import Any, Mapping, Sequence


def build_alternative_explanation(
    *,
    rank: int,
    primary_segments: Sequence[str],
    alt_segments: Sequence[str],
    segment_names: Mapping[str, str],
    additional_distance_m: float,
    overlap_ratio: float,
    unknown_condition_segments: Sequence[str],
) -> str:
    """Build a deterministic human-readable explanation for an alternative route."""
    avoided = [sid for sid in primary_segments if sid not in set(alt_segments)]
    added = [sid for sid in alt_segments if sid not in set(primary_segments)]

    avoid_text = (
        ", ".join(f"{segment_names.get(s, s)} ({s})" for s in avoided[:2])
        if avoided
        else "none"
    )
    corridor_text = (
        ", ".join(f"{segment_names.get(s, s)} ({s})" for s in added[:2])
        if added
        else "parallel segments"
    )
    overlap_pct = round(overlap_ratio * 100.0, 1)

    parts = [
        f"Alternative {rank} avoids {avoid_text} and uses {corridor_text}.",
        f"It adds {additional_distance_m:+.2f} m and shares {overlap_pct}% of its road length with the primary route.",
    ]
    if unknown_condition_segments:
        parts.append(
            f"Includes {len(unknown_condition_segments)} segment(s) with incomplete/unknown observations ({', '.join(unknown_condition_segments)})."
        )
    return " ".join(parts)


def rank_and_enrich_alternatives(
    *,
    primary_route: Mapping[str, Any],
    candidates: Sequence[dict[str, Any]],
    segment_names: Mapping[str, str],
) -> list[dict[str, Any]]:
    """Deterministically rank selected diverse alternatives and attach metrics."""
    prim_dist = float(primary_route["total_distance_m"])
    prim_segs = list(primary_route["segment_ids"])

    sorted_candidates = sorted(
        candidates,
        key=lambda c: (
            float(c["routing_cost"]),
            float(c["total_distance_m"]),
            -float(c["diversity_score"]),
            tuple(c["segment_ids"]),
        ),
    )

    ranked: list[dict[str, Any]] = []
    for idx, cand in enumerate(sorted_candidates, start=1):
        dist = float(cand["total_distance_m"])
        add_dist = round(dist - prim_dist, 2)
        add_pct = round((add_dist / prim_dist) * 100.0, 2) if prim_dist > 0.0 else 0.0
        metrics = cand["metrics"]
        unknown_segs = [
            s
            for s in cand["segment_ids"]
            if any(
                f == f"unknown_condition:{s}" or f == f"unknown_suitability:{s}"
                for f in cand.get("uncertainty_flags", [])
            )
        ]
        explanation = build_alternative_explanation(
            rank=idx,
            primary_segments=prim_segs,
            alt_segments=cand["segment_ids"],
            segment_names=segment_names,
            additional_distance_m=add_dist,
            overlap_ratio=float(cand["overlap_ratio"]),
            unknown_condition_segments=unknown_segs,
        )
        ranked.append(
            {
                "route_id": f"ALT-{idx:03d}",
                "rank": idx,
                "label": f"Alternative {idx}",
                "vehicle": cand["vehicle"],
                "policy": cand["policy"],
                "node_ids": cand["node_ids"],
                "segment_ids": cand["segment_ids"],
                "directed_edges": cand["directed_edges"],
                "total_distance_m": dist,
                "cost_score": float(cand["routing_cost"]),
                "routing_cost": float(cand["routing_cost"]),
                "additional_distance_m": add_dist,
                "additional_distance_percent": add_pct,
                "shared_length_m": float(cand["shared_length_m"]),
                "overlap_ratio": float(cand["overlap_ratio"]),
                "overlap_percent": round(float(cand["overlap_ratio"]) * 100.0, 1),
                "diversity_score": float(cand["diversity_score"]),
                "diversity_percent": round(float(cand["diversity_score"]) * 100.0, 1),
                "segment_count": len(cand["segment_ids"]),
                "min_known_width_m": metrics.get("min_known_width_m"),
                "bridge_count": metrics.get("bridge_count", 0),
                "waterlogging_prone_count": metrics.get("waterlogging_prone_count", 0),
                "unknown_condition_count": metrics.get("unknown_condition_count", 0),
                "uncertainty_flags": cand.get("uncertainty_flags", []),
                "geometry": cand["geometry"],
                "explanation": explanation,
                "is_vehicle_aware": cand.get("is_vehicle_aware", True),
                "provenance": cand.get("provenance", "unknown"),
            }
        )
    return ranked
