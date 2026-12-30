"""Pydantic v2 schemas aligned with contracts/schemas/simulation.schema.json."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.enums import RoadCondition, SeverityLevel, VehicleCategory
from app.schemas.common import APIResponse
from app.schemas.routing import RouteEndpointRef, RouteOption
from app.schemas.villages import (
    SCENARIO_ID_PATTERN,
    SEGMENT_ID_PATTERN,
    UTC_TS_PATTERN,
    VILLAGE_ID_PATTERN,
)

PublicScenarioType = Literal["normal", "heavy_rain", "waterlogging", "custom_closure"]


class SimulationAffectedSegment(BaseModel):
    """Individual simulated segment state override/outcome."""

    model_config = ConfigDict(extra="forbid")

    segment_id: str = Field(..., pattern=SEGMENT_ID_PATTERN)
    condition: RoadCondition
    closed: bool
    severity: SeverityLevel
    reason: str = Field(..., min_length=1)


class ScenarioMetadata(BaseModel):
    """Canonical authoritative scenario preset metadata (SC-001..SC-005)."""

    model_config = ConfigDict(extra="forbid")

    scenario_id: str = Field(..., pattern=SCENARIO_ID_PATTERN)
    village_id: str = Field(..., pattern=VILLAGE_ID_PATTERN)
    name: str = Field(..., min_length=1)
    scenario_type: PublicScenarioType
    is_simulation: Literal[True] = True
    provenance: Literal["simulated"] = "simulated"
    reference_timestamp: str = Field(..., min_length=1)
    description: str
    explanation: str
    parameters: dict[str, Any] = Field(default_factory=dict)
    affected_segments: list[SimulationAffectedSegment] = Field(default_factory=list)


class ScenarioListPayload(BaseModel):
    """Data payload for GET /api/v1/simulations/scenarios."""

    model_config = ConfigDict(extra="forbid")

    village_id: str = Field(..., pattern=VILLAGE_ID_PATTERN)
    scenarios: list[ScenarioMetadata]


ScenarioListResponse = APIResponse[ScenarioListPayload]


class SimulationRequest(BaseModel):
    """Canonical request for POST /api/v1/simulations/monsoon."""

    model_config = ConfigDict(extra="forbid")

    village_id: str = Field(..., pattern=VILLAGE_ID_PATTERN)
    origin: RouteEndpointRef | None = None
    destination: RouteEndpointRef | None = None
    vehicle: VehicleCategory
    scenario_id: str | None = Field(default=None, pattern=SCENARIO_ID_PATTERN)
    scenario_type: PublicScenarioType | None = None
    affected_segments: list[SimulationAffectedSegment] = Field(default_factory=list)
    custom_closed_segment_ids: list[str] = Field(default_factory=list)
    parameters: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _require_scenario_selector(self) -> SimulationRequest:
        if self.scenario_id is None and self.scenario_type is None:
            raise ValueError("Either scenario_id or scenario_type must be supplied.")
        return self


class RouteComparison(BaseModel):
    """Baseline vs simulated reachability and distance delta comparison."""

    model_config = ConfigDict(extra="forbid")

    baseline_reachable: bool
    simulated_reachable: bool
    baseline_distance_m: float | None = Field(default=None, ge=0.0)
    simulated_distance_m: float | None = Field(default=None, ge=0.0)
    distance_delta_m: float | None = None
    detour_required: bool
    summary: str = Field(..., min_length=1)


class SimulationResult(BaseModel):
    """Canonical Monsoon Reachability Simulator result preserving simulated provenance."""

    model_config = ConfigDict(extra="forbid")

    simulation_id: str = Field(..., min_length=1)
    village_id: str = Field(..., pattern=VILLAGE_ID_PATTERN)
    scenario_id: str | None = Field(default=None, pattern=SCENARIO_ID_PATTERN)
    scenario_type: PublicScenarioType
    name: str = Field(..., min_length=1)
    vehicle: VehicleCategory
    is_simulation: Literal[True] = True
    is_simulated: Literal[True] = True
    provenance: Literal["simulated"] = "simulated"
    affected_segments: list[SimulationAffectedSegment] = Field(default_factory=list)
    affected_segment_ids: list[str] = Field(default_factory=list)
    closed_segment_ids: list[str] = Field(default_factory=list)
    connected_component_count: int = Field(..., ge=0)
    baseline_component_count: int = Field(..., ge=0)
    disconnected_node_ids: list[str] = Field(default_factory=list)
    unreachable_facility_ids: list[str] = Field(default_factory=list)
    baseline_route: RouteOption | None = None
    simulated_route: RouteOption | None = None
    route_comparison: RouteComparison | None = None
    restrictions: list[str] = Field(default_factory=list)
    explanation: str = Field(..., min_length=1)
    disclaimer: str = Field(..., min_length=1)
    simulated_at: str = Field(..., pattern=UTC_TS_PATTERN)


SimulationResponse = APIResponse[SimulationResult]
