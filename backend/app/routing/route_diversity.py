"""Distance-weighted route overlap and diversity metrics."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Sequence


@dataclass(frozen=True)
class DiversityConfig:
    """Configurable product defaults for alternative route diversity filtering."""

    max_overlap_ratio: float = 0.80
    max_alternatives: int = 3
    max_candidates: int = 30
    max_detour_factor: float | None = None

    def __post_init__(self) -> None:
        if not (0.0 <= self.max_overlap_ratio <= 1.0):
            raise ValueError("max_overlap_ratio must be in [0.0, 1.0].")
        if self.max_alternatives < 0:
            raise ValueError("max_alternatives must be >= 0.")
        if self.max_candidates < 1:
            raise ValueError("max_candidates must be >= 1.")
        if self.max_detour_factor is not None and self.max_detour_factor < 1.0:
            raise ValueError("max_detour_factor must be >= 1.0 when provided.")


def compute_route_overlap(
    route_a_segments: Sequence[str],
    route_b_segments: Sequence[str],
    segment_lengths_m: Mapping[str, float],
) -> dict[str, float]:
    """Compute distance-weighted shared length, overlap ratio, and diversity score.

    Uses stable physical segment IDs so opposite traversals of the same physical
    road segment count as sharing that road.
    """
    set_a = set(route_a_segments)
    set_b = set(route_b_segments)

    len_a = sum(float(segment_lengths_m.get(sid, 0.0)) for sid in route_a_segments)
    len_b = sum(float(segment_lengths_m.get(sid, 0.0)) for sid in route_b_segments)
    shared_ids = set_a & set_b
    shared_length_m = sum(float(segment_lengths_m.get(sid, 0.0)) for sid in shared_ids)

    min_len = min(len_a, len_b)
    if min_len <= 0.0:
        same = list(route_a_segments) == list(route_b_segments)
        overlap_ratio = 1.0 if same else 0.0
        return {
            "shared_length_m": 0.0,
            "overlap_ratio": overlap_ratio,
            "diversity_score": round(1.0 - overlap_ratio, 4),
        }

    overlap_ratio = min(1.0, max(0.0, shared_length_m / min_len))
    diversity_score = max(0.0, 1.0 - overlap_ratio)
    return {
        "shared_length_m": round(shared_length_m, 2),
        "overlap_ratio": round(overlap_ratio, 4),
        "diversity_score": round(diversity_score, 4),
    }
