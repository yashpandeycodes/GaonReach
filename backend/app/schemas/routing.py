"""Pydantic v2 schemas aligned with contracts/schemas/routing.schema.json and handover.schema.json."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.enums import DataProvenance, RoutingOutcome, VehicleCategory
from app.schemas.common import APIResponse
from app.schemas.villages import (
    GeoJSONLineString,
    GeoJSONPoint,
    NODE_ID_PATTERN,
    SCENARIO_ID_PATTERN,
    SEGMENT_ID_PATTERN,
    UTC_TS_PATTERN,
    VILLAGE_ID_PATTERN,
    _validate_lon_lat_pair,
)

RoutingReasonCode = Literal[
    "disconnected_network",
    "confirmed_closures",
    "vehicle_unsuitable",
    "snap_failed",
    "insufficient_evidence",
]


class RouteEndpointRef(BaseModel):
    """Canonical origin/destination reference by node_id and/or WGS84 coordinates."""

    model_config = ConfigDict(extra="forbid")

    node_id: str | None = Field(default=None, pattern=NODE_ID_PATTERN)
    coordinates: list[float] | None = Field(default=None, min_length=2, max_length=2)

    @field_validator("coordinates", mode="after")
    @classmethod
    def _validate_coords(cls, value: list[float] | None) -> list[float] | None:
        if value is None:
            return None
        return _validate_lon_lat_pair(value)

    @model_validator(mode="after")
    def _require_node_or_coords(self) -> RouteEndpointRef:
        if self.node_id is None and self.coordinates is None:
            raise ValueError("RouteEndpointRef requires node_id, coordinates, or both.")
        return self


class RouteCalculateRequest(BaseModel):
    """Canonical request for POST /api/v1/routes/calculate."""

    model_config = ConfigDict(extra="forbid")

    village_id: str = Field(..., pattern=VILLAGE_ID_PATTERN)
    origin: RouteEndpointRef
    destination: RouteEndpointRef
    vehicle: VehicleCategory
    scenario_id: str | None = Field(default=None, pattern=SCENARIO_ID_PATTERN)
    max_alternatives: int = Field(default=2, ge=0, le=5)
    avoid_segment_ids: list[str] = Field(default_factory=list)
    prefer_verified_roads: bool = True
    requested_at: datetime | None = None

    @field_validator("avoid_segment_ids", mode="after")
    @classmethod
    def _validate_avoid_segments(cls, value: list[str]) -> list[str]:
        import re

        pat = re.compile(SEGMENT_ID_PATTERN)
        for item in value:
            if not pat.fullmatch(item):
                raise ValueError(f"Invalid segment ID {item!r} in avoid_segment_ids.")
        return value


class NearestSegmentSnap(BaseModel):
    """Snap telemetry matching routing.schema.json."""

    model_config = ConfigDict(extra="forbid")

    segment_id: str = Field(..., pattern=SEGMENT_ID_PATTERN)
    snapped_point: GeoJSONPoint
    distance_m: float = Field(..., ge=0.0)
    fraction_along_segment: float = Field(..., ge=0.0, le=1.0)


class RouteOption(BaseModel):
    """Canonical primary or alternative route payload."""

    model_config = ConfigDict(extra="forbid")

    route_id: str = Field(..., min_length=1)
    rank: int = Field(..., ge=1)
    label: str = Field(..., min_length=1)
    role: Literal["primary", "alternative", "reference", "restricted"]
    segment_ids: list[str] = Field(..., min_length=1)
    node_ids: list[str] = Field(..., min_length=2)
    geometry: GeoJSONLineString
    total_distance_m: float = Field(..., ge=0.0)
    estimated_duration_s: float | None = Field(default=None, ge=0.0)
    cost_score: float = Field(..., ge=0.0)
    condition_summary: dict[str, int] = Field(default_factory=dict)
    evidence_references: list[str] = Field(default_factory=list)
    restrictions: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    uncertainty_flags: list[str] = Field(default_factory=list)
    similarity_ratio: float | None = Field(default=None, ge=0.0, le=1.0)
    explanation: str = Field(..., min_length=1)


class HandoverRequest(BaseModel):
    """Canonical request for POST /api/v1/routes/handover."""

    model_config = ConfigDict(extra="forbid")

    village_id: str = Field(..., pattern=VILLAGE_ID_PATTERN)
    origin: RouteEndpointRef
    destination: RouteEndpointRef
    primary_vehicle: VehicleCategory
    scenario_id: str | None = Field(default=None, pattern=SCENARIO_ID_PATTERN)
    avoid_segment_ids: list[str] = Field(default_factory=list)


class HandoverPointResult(BaseModel):
    """Canonical handover candidate outcome matching contracts/schemas/handover.schema.json."""

    model_config = ConfigDict(extra="forbid")

    found: bool
    village_id: str = Field(..., pattern=VILLAGE_ID_PATTERN)
    node_id: str | None = Field(default=None, pattern=NODE_ID_PATTERN)
    segment_id: str | None = Field(default=None, pattern=SEGMENT_ID_PATTERN)
    location: GeoJSONPoint | None = None
    primary_vehicle: VehicleCategory
    suggested_secondary_vehicle: VehicleCategory | None = None
    remaining_distance_m: float | None = Field(default=None, ge=0.0)
    blocking_segment_ids: list[str] = Field(default_factory=list)
    reason: str = Field(..., min_length=1)
    warnings: list[str] = Field(default_factory=list)
    is_simulated: bool
    provenance: DataProvenance
    disclaimer: str = Field(..., min_length=1)
    computed_at: str = Field(..., pattern=UTC_TS_PATTERN)


HandoverResponse = APIResponse[HandoverPointResult]


class RouteCalculateResult(BaseModel):
    """Canonical route calculation response payload matching routing.schema.json."""

    model_config = ConfigDict(extra="forbid")

    status: RoutingOutcome
    village_id: str = Field(..., pattern=VILLAGE_ID_PATTERN)
    vehicle: VehicleCategory
    scenario_id: str | None = Field(default=None, pattern=SCENARIO_ID_PATTERN)
    is_simulated: bool
    provenance: DataProvenance
    origin_snap: NearestSegmentSnap | None = None
    destination_snap: NearestSegmentSnap | None = None
    recommended_route: RouteOption | None = None
    alternatives: list[RouteOption] = Field(default_factory=list)
    handover: HandoverPointResult | None = None
    blocking_segment_ids: list[str] = Field(default_factory=list)
    reason_code: RoutingReasonCode | None = None
    warnings: list[str] = Field(default_factory=list)
    uncertainty_flags: list[str] = Field(default_factory=list)
    disclaimer: str = Field(..., min_length=1)
    computed_at: str = Field(..., pattern=UTC_TS_PATTERN)


RouteCalculateResponse = APIResponse[RouteCalculateResult]
