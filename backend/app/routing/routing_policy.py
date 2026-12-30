"""Configurable routing policies and illustrative edge-cost weights."""

from __future__ import annotations

import math
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator


class RoutingPolicy(StrEnum):
    """Supported routing evaluation policies.

    - ``SHORTEST_DISTANCE``: Reference physical-distance routing; respects
      directionality and explicit exclusions only. Does not claim vehicle suitability.
    - ``VEHICLE_AWARE``: Enforces vehicle constraints, closures, and condition
      penalties while surfacing uncertain/missing evidence transparently.
    - ``EVIDENCE_STRICT``: Enforces vehicle constraints and additionally rejects
      segments lacking required supporting evidence, stale evidence, or
      unresolved conflicts. Never silently falls back to a weaker policy.
    """

    SHORTEST_DISTANCE = "shortest_distance"
    VEHICLE_AWARE = "vehicle_aware"
    EVIDENCE_STRICT = "evidence_strict"


class CostWeightsConfig(BaseModel):
    """Illustrative distance-equivalent penalty weights (per 100 m of road).

    All weights are non-negative and finite, scaling linearly with segment
    length so splitting a road into two segments never double-counts penalties.
    """

    model_config = ConfigDict(extra="forbid")

    is_demo_config: bool = True
    condition_penalties_per_100m: dict[str, float] = Field(
        default_factory=lambda: {
            "normal": 0.0,
            "potholes": 25.0,
            "damaged": 60.0,
            "muddy": 75.0,
            "waterlogging": 150.0,
            "obstruction": 200.0,
            "unknown": 0.0,
        }
    )
    surface_penalties_per_100m: dict[str, float] = Field(
        default_factory=lambda: {
            "paved": 0.0,
            "concrete": 0.0,
            "gravel": 15.0,
            "mixed": 20.0,
            "dirt": 45.0,
            "unknown": 0.0,
        }
    )
    caution_assessment_penalty_per_100m: float = Field(default=50.0, ge=0.0)
    uncertainty_penalty_per_100m: float = Field(default=15.0, ge=0.0)
    conflict_penalty_per_100m: float = Field(default=40.0, ge=0.0)
    aging_freshness_penalty_per_100m: float = Field(default=10.0, ge=0.0)
    stale_freshness_penalty_per_100m: float = Field(default=25.0, ge=0.0)

    @model_validator(mode="after")
    def _validate_finite_non_negative(self) -> CostWeightsConfig:
        for mapping in (
            self.condition_penalties_per_100m,
            self.surface_penalties_per_100m,
        ):
            for key, val in mapping.items():
                if not math.isfinite(val) or val < 0.0:
                    raise ValueError(
                        f"Penalty for '{key}' must be finite and >= 0, got {val!r}."
                    )
        for scalar in (
            self.caution_assessment_penalty_per_100m,
            self.uncertainty_penalty_per_100m,
            self.conflict_penalty_per_100m,
            self.aging_freshness_penalty_per_100m,
            self.stale_freshness_penalty_per_100m,
        ):
            if not math.isfinite(scalar) or scalar < 0.0:
                raise ValueError(f"Scalar penalty must be finite and >= 0, got {scalar!r}.")
        return self


def parse_routing_policy(policy: RoutingPolicy | str) -> RoutingPolicy:
    """Normalize string or enum into ``RoutingPolicy``."""
    if isinstance(policy, RoutingPolicy):
        return policy
    normalized = str(policy).strip().lower()
    try:
        return RoutingPolicy(normalized)
    except ValueError as exc:
        raise ValueError(
            f"Unsupported routing policy '{policy}'. "
            f"Choose from: {[p.value for p in RoutingPolicy]}."
        ) from exc
