"""Typed Pydantic v2 models for the Monsoon Reachability Simulator."""

from __future__ import annotations

import math
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from ..constants import VehicleCategory
from ..routing_policy import RoutingPolicy

SIMULATION_LIMITATIONS: tuple[str, ...] = (
    "Synthetic scenario model for hackathon demonstration only.",
    "Rainfall intensity (0-100) is a synthetic severity index, not measured mm/hr or flood depth.",
    "Not a validated hydrological model, weather forecast, or operational dispatch system.",
    "All simulated restrictions and handover candidates require human field confirmation.",
)


class ScenarioType(StrEnum):
    NORMAL = "normal"
    LIGHT_RAIN = "light_rain"
    MODERATE_RAIN = "moderate_rain"
    HEAVY_RAIN = "heavy_rain"
    EXTREME_RAIN = "extreme_rain"
    LOCALIZED_WATERLOGGING = "localized_waterlogging"
    BRIDGE_CLOSURE = "bridge_closure"
    RESTRICTED_FINAL_LANE = "restricted_final_lane"
    CUSTOM_CLOSURE = "custom_closure"


class TemporarySegmentState(StrEnum):
    UNAFFECTED = "unaffected"
    CAUTION = "caution"
    DEGRADED = "degraded"
    WATERLOGGING = "waterlogging"
    RESTRICTED = "restricted"
    CLOSED = "closed"
    INSUFFICIENT_INFORMATION = "insufficient_information"


class MonsoonSimulationRequest(BaseModel):
    """Validated input request for a Monsoon Reachability Simulation."""

    model_config = ConfigDict(extra="forbid")

    village_id: str = "V-001"
    origin_node_id: str = Field(..., min_length=1)
    destination_node_id: str = Field(..., min_length=1)
    vehicle: VehicleCategory = VehicleCategory.AMBULANCE
    scenario: str = "heavy_rain"
    rainfall_intensity: float | None = Field(
        default=None,
        ge=0.0,
        le=100.0,
        description="Synthetic severity index in [0, 100]. Not measured rainfall.",
    )
    policy: RoutingPolicy = RoutingPolicy.VEHICLE_AWARE
    excluded_segment_ids: list[str] = Field(default_factory=list)
    custom_overrides: list[dict[str, Any]] = Field(default_factory=list)
    include_alternatives: bool = True
    include_handover: bool = True
    include_network_impact: bool = True
    max_alternatives: int = Field(default=3, ge=0, le=5)

    @field_validator("rainfall_intensity")
    @classmethod
    def _validate_finite_intensity(cls, value: float | None) -> float | None:
        if value is not None and not math.isfinite(value):
            raise ValueError("rainfall_intensity must be finite and between 0 and 100.")
        return value

    @field_validator("excluded_segment_ids")
    @classmethod
    def _validate_unique_closures(cls, value: list[str]) -> list[str]:
        if len(value) != len(set(value)):
            raise ValueError("Duplicate segment IDs in excluded_segment_ids are not allowed.")
        return value


class RoadVulnerabilityResult(BaseModel):
    """Explainable synthetic vulnerability score for a single road segment."""

    model_config = ConfigDict(extra="forbid")

    segment_id: str
    vulnerability_index: float = Field(..., ge=0.0, le=100.0)
    scenario_impact_index: float = Field(..., ge=0.0, le=100.0)
    contributing_factors: list[str] = Field(default_factory=list)
    has_missing_attributes: bool = False
    source: Literal["synthetic_scenario_model"] = "synthetic_scenario_model"
