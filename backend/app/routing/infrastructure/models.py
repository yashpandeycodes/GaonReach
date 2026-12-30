"""Typed response models for infrastructure vulnerability analysis."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from ..constants import VehicleCategory


class InfrastructureModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class InfrastructureAnalysisRequest(InfrastructureModel):
    village_id: str = "V-001"
    origin_node_id: str = "N-001"
    vehicle: VehicleCategory = VehicleCategory.AMBULANCE
    scenario: str = "normal"
    policy: Literal["shortest_distance", "vehicle_aware", "evidence_strict"] = (
        "vehicle_aware"
    )
    include_centrality: bool = True
    include_junction_analysis: bool = True
    include_restoration: bool = True


class StructuralBridge(InfrastructureModel):
    segment_id: str
    road_name: str
    start_node_id: str
    end_node_id: str
    geometry: dict[str, Any]
    is_physical_bridge: bool
    is_graph_bridge: Literal[True] = True
    component_count_before: int = Field(ge=0)
    component_count_after: int = Field(ge=0)
    separated_node_components: list[list[str]] = Field(default_factory=list)
    provenance: str = "unknown"


class CriticalJunction(InfrastructureModel):
    node_id: str
    junction_name: str
    coordinates: tuple[float, float]
    connected_segment_ids: list[str] = Field(default_factory=list)
    component_count_before: int = Field(ge=0)
    component_count_after: int = Field(ge=0)
    affected_residential_ids: list[str] = Field(default_factory=list)
    affected_facility_ids: list[str] = Field(default_factory=list)
    vehicle: str | None = None
    scenario: str = "normal"
    criticality_type: Literal[
        "structural", "vehicle_access", "scenario_induced"
    ] = "structural"
    explanation: str
    is_simulated: Literal[True] = True


class SegmentCentrality(InfrastructureModel):
    segment_id: str
    road_name: str
    edge_betweenness: float = Field(ge=0.0, le=1.0)
    measure: Literal["normalized_network_dependency"] = (
        "normalized_network_dependency"
    )
    interpretation: str = "Network dependency indicator; not measured traffic volume."


class SegmentFailureResult(InfrastructureModel):
    segment_id: str
    road_name: str
    status: Literal["evaluated", "already_restricted", "vehicle_ineligible"]
    is_structural_bridge: bool
    is_physical_bridge: bool
    vehicle: str
    scenario: str
    vehicle_eligible_before_failure: bool
    baseline_reachable_destination_count: int = Field(ge=0)
    remaining_reachable_destination_count: int = Field(ge=0)
    baseline_accessibility_percent: float | None = Field(default=None, ge=0, le=100)
    remaining_accessibility_percent: float | None = Field(default=None, ge=0, le=100)
    newly_isolated_residential_ids: list[str] = Field(default_factory=list)
    residential_loss_percentage: float | None = Field(default=None, ge=0, le=100)
    newly_inaccessible_facility_ids: list[str] = Field(default_factory=list)
    destinations_with_detour: int = Field(default=0, ge=0)
    average_additional_distance_m: float | None = Field(default=None, ge=0)
    median_additional_distance_m: float | None = Field(default=None, ge=0)
    maximum_additional_distance_m: float | None = Field(default=None, ge=0)
    total_additional_distance_m: float | None = Field(default=None, ge=0)
    alternative_connection_available: bool
    alternative_connection_distance_m: float | None = Field(default=None, ge=0)
    detour_ratio: float | None = Field(default=None, ge=0)
    explanation: str
    limitations: list[str] = Field(default_factory=list)
    is_simulated: Literal[True] = True


class JunctionFailureResult(InfrastructureModel):
    node_id: str
    junction_name: str
    component_count_before: int = Field(ge=0)
    component_count_after: int = Field(ge=0)
    affected_residential_ids: list[str] = Field(default_factory=list)
    affected_facility_ids: list[str] = Field(default_factory=list)
    origin_node_id: str
    removed_origin: bool = False
    is_simulated: Literal[True] = True


class NetworkRedundancy(InfrastructureModel):
    segment_id: str
    road_name: str
    is_only_physical_connection: bool
    alternative_connection_available: bool
    alternative_connection_distance_m: float | None = Field(default=None, ge=0)
    segment_length_m: float = Field(gt=0)
    detour_ratio: float | None = Field(default=None, ge=0)
    vehicle_alternative_available: bool | None = None
    scenario_alternative_available: bool | None = None


class InfrastructurePriority(InfrastructureModel):
    rank: int = Field(ge=1)
    segment_id: str
    road_name: str
    priority_score: float = Field(ge=0, le=100)
    category: Literal[
        "critical", "high", "medium", "low", "insufficient_information"
    ]
    score_components: dict[str, float | None]
    affected_residential_ids: list[str]
    affected_facility_ids: list[str]
    failure_result: SegmentFailureResult
    review_flags: list[str] = Field(default_factory=list)
    explanation: str
    is_simulated: Literal[True] = True


class RoadRestorationResult(InfrastructureModel):
    segment_id: str
    road_name: str
    vehicle: str
    scenario: str
    previously_restricted: bool
    previous_accessibility_percent: float | None = Field(default=None, ge=0, le=100)
    restored_accessibility_percent: float | None = Field(default=None, ge=0, le=100)
    accessibility_change_percentage_points: float | None = None
    newly_reconnected_residential_ids: list[str] = Field(default_factory=list)
    newly_reconnected_facility_ids: list[str] = Field(default_factory=list)
    avoided_additional_distance_m: float | None = None
    remaining_restricted_segment_ids: list[str] = Field(default_factory=list)
    explanation: str
    is_simulated: Literal[True] = True


class VillageInfrastructureSummary(InfrastructureModel):
    village_id: str
    vehicle: str
    scenario: str
    is_simulation: bool
    summary: dict[str, int | float | None]
    priority_roads: list[InfrastructurePriority]
    critical_junctions: list[CriticalJunction]
    restoration_candidates: list[RoadRestorationResult]
    recommended_inspections: list[str]
    limitations: list[str] = Field(default_factory=list)
