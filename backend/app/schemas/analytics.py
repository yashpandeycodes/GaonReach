"""Pydantic v2 schemas aligned with bottleneck.schema.json and analytics.schema.json."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import DataProvenance, FacilityCategory
from app.schemas.common import APIResponse
from app.schemas.simulations import PublicScenarioType
from app.schemas.villages import (
    FACILITY_ID_PATTERN,
    NODE_ID_PATTERN,
    SCENARIO_ID_PATTERN,
    SEGMENT_ID_PATTERN,
    UTC_TS_PATTERN,
    VILLAGE_ID_PATTERN,
)

MetricSource = Literal[
    "database_aggregation",
    "ai_module",
    "routing_engine",
    "simulation",
    "synthetic_fixture",
]


class BridgeImpact(BaseModel):
    """Single-point-of-failure bridge isolation impact matching bottleneck.schema.json."""

    model_config = ConfigDict(extra="forbid")

    segment_id: str = Field(..., pattern=SEGMENT_ID_PATTERN)
    segment_name: str | None = None
    disconnected_residential_count: int = Field(..., ge=0)
    disconnected_facility_count: int = Field(..., ge=0)
    disconnected_facility_ids: list[str] = Field(default_factory=list)
    disconnected_node_ids: list[str] = Field(default_factory=list)
    note: str = Field(..., min_length=1)


class BottleneckAnalysisResult(BaseModel):
    """Infrastructure bottleneck output matching contracts/schemas/bottleneck.schema.json."""

    model_config = ConfigDict(extra="forbid")

    village_id: str = Field(..., pattern=VILLAGE_ID_PATTERN)
    scenario_id: str | None = Field(default=None, pattern=SCENARIO_ID_PATTERN)
    scenario_type: PublicScenarioType
    is_simulated: bool
    provenance: DataProvenance
    connected_component_count: int = Field(..., ge=0)
    critical_segment_ids: list[str] = Field(default_factory=list)
    critical_node_ids: list[str] = Field(default_factory=list)
    isolated_facility_ids: list[str] = Field(default_factory=list)
    bridge_impacts: list[BridgeImpact] = Field(default_factory=list)
    vulnerability_notes: dict[str, str] = Field(default_factory=dict)
    computed_at: str = Field(..., pattern=UTC_TS_PATTERN)


BottleneckResponse = APIResponse[BottleneckAnalysisResult]


class AnalyticsMetricSources(BaseModel):
    """Per-metric computation provenance attribution matching analytics.schema.json."""

    model_config = ConfigDict(extra="forbid")

    road_condition_distribution: MetricSource
    report_counts: MetricSource
    evidence_freshness_distribution: MetricSource
    access_critical_segment_ids: MetricSource
    essential_facility_accessibility: MetricSource


class ReportCountsSummary(BaseModel):
    """Citizen report adjudication distribution."""

    model_config = ConfigDict(extra="forbid")

    total: int = Field(..., ge=0)
    pending: int = Field(..., ge=0)
    verified: int = Field(..., ge=0)
    rejected: int = Field(..., ge=0)
    disputed: int = Field(..., ge=0)


class EvidenceFreshnessDistribution(BaseModel):
    """Observation freshness breakdown."""

    model_config = ConfigDict(extra="forbid")

    fresh: int = Field(..., ge=0)
    aging: int = Field(..., ge=0)
    stale: int = Field(..., ge=0)
    unknown: int = Field(..., ge=0)


class FacilityAccessibilitySummary(BaseModel):
    """Per-facility reachability for ambulance and two_wheeler (nullable if unknown)."""

    model_config = ConfigDict(extra="forbid")

    facility_id: str = Field(..., pattern=FACILITY_ID_PATTERN)
    name: str = Field(..., min_length=1)
    category: FacilityCategory
    reachable_by_ambulance: bool | None = None
    reachable_by_two_wheeler: bool | None = None
    status_note: str = Field(..., min_length=1)


class BottleneckSummary(BaseModel):
    """Aggregate bottleneck counts embedded inside analytics responses."""

    model_config = ConfigDict(extra="forbid")

    connected_component_count: int = Field(..., ge=0)
    critical_segment_count: int = Field(..., ge=0)
    critical_node_count: int = Field(..., ge=0)


class VillageAnalyticsResult(BaseModel):
    """Administrator village analytics payload matching contracts/schemas/analytics.schema.json."""

    model_config = ConfigDict(extra="forbid")

    village_id: str = Field(..., pattern=VILLAGE_ID_PATTERN)
    is_synthetic: bool
    metric_sources: AnalyticsMetricSources
    total_road_segments: int = Field(..., ge=0)
    total_road_length_m: float = Field(..., ge=0.0)
    road_condition_distribution: dict[str, int] = Field(default_factory=dict)
    report_counts: ReportCountsSummary
    evidence_freshness_distribution: EvidenceFreshnessDistribution
    access_critical_segment_ids: list[str] = Field(default_factory=list)
    essential_facility_accessibility: list[FacilityAccessibilitySummary] = Field(default_factory=list)
    bottleneck_summary: BottleneckSummary
    generated_at: str = Field(..., pattern=UTC_TS_PATTERN)


AnalyticsResponse = APIResponse[VillageAnalyticsResult]
