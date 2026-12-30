"""Interface definitions, data models, and protocols for GaonReach routing.

Phase 0 note:
    This module intentionally contains **no routing algorithm implementations**
    and returns **no fabricated results**. It establishes typed Pydantic v2
    models and ``typing.Protocol`` contracts for planned Member 4 capabilities:

    - ``build_road_graph()``
    - ``find_nearest_segment()``
    - ``calculate_shortest_route()``
    - ``calculate_vehicle_route()``
    - ``calculate_alternative_routes()``
    - ``simulate_monsoon()``
    - ``find_handover_point()``
    - ``analyse_bottlenecks()``

    All schemas here are proposed contracts pending alignment with Member 2
    (backend/database) and Member 3 (AI/ML). See
    ``docs/routing/DATA_CONTRACT_PROPOSAL.md`` for JSON examples.
"""

from datetime import datetime
from typing import Any, Literal, Protocol, Sequence, TypeAlias, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field

from .constants import (
    DataProvenance,
    RoadCondition,
    SimulationScenario,
    VehicleCategory,
    VerificationStatus,
)

# GeoJSON coordinate order is strictly [longitude, latitude] in WGS84 (EPSG:4326).
Coordinate: TypeAlias = tuple[float, float]


class GeoJSONPoint(BaseModel):
    """WGS84 GeoJSON Point geometry ([longitude, latitude])."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["Point"] = "Point"
    coordinates: tuple[float, float] = Field(
        ...,
        description="Point position as [longitude, latitude] in EPSG:4326.",
    )


class GeoJSONLineString(BaseModel):
    """WGS84 GeoJSON LineString geometry (sequence of [longitude, latitude])."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["LineString"] = "LineString"
    coordinates: list[tuple[float, float]] = Field(
        ...,
        min_length=2,
        description="Ordered positions as [longitude, latitude] pairs in EPSG:4326.",
    )


class RoadNode(BaseModel):
    """Proposed schema for a topological node (intersection or endpoint)."""

    model_config = ConfigDict(extra="forbid")

    node_id: str = Field(..., min_length=1, description="Stable string node identifier.")
    geometry: GeoJSONPoint
    node_type: Literal["intersection", "endpoint", "landmark", "facility", "boundary"] = (
        "intersection"
    )
    name: str | None = None
    provenance: DataProvenance = DataProvenance.UNKNOWN
    verification_status: VerificationStatus = VerificationStatus.UNVERIFIED
    updated_at: datetime | None = None


class RoadSegment(BaseModel):
    """Proposed schema for a directed or bidirectional road segment."""

    model_config = ConfigDict(extra="forbid")

    segment_id: str = Field(
        ..., min_length=1, description="Stable string segment identifier."
    )
    from_node_id: str = Field(..., min_length=1)
    to_node_id: str = Field(..., min_length=1)
    bidirectional: bool = True
    geometry: GeoJSONLineString
    length_m: float = Field(..., gt=0, description="Segment length in metres.")
    width_m: float | None = Field(
        default=None,
        gt=0,
        description="Observed or surveyed road width in metres; null if unknown.",
    )
    surface: str | None = Field(
        default=None,
        description="Surface descriptor (e.g., paved, gravel, earthen); null if unknown.",
    )
    condition: RoadCondition = RoadCondition.UNKNOWN
    is_closed_confirmed: bool = Field(
        default=False,
        description="True only when a closure is explicitly confirmed (not merely uncertain).",
    )
    provenance: DataProvenance = DataProvenance.UNKNOWN
    verification_status: VerificationStatus = VerificationStatus.UNVERIFIED
    confidence: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Optional confidence score (0.0-1.0); null if unavailable.",
    )
    observed_at: datetime | None = None
    updated_at: datetime | None = None


class VehicleSuitabilityAssessment(BaseModel):
    """Proposed suitability input supplied by Member 3 for a segment and vehicle."""

    model_config = ConfigDict(extra="forbid")

    segment_id: str = Field(..., min_length=1)
    vehicle: VehicleCategory
    passability: Literal["passable", "caution", "impassable", "unknown"] = "unknown"
    condition: RoadCondition = RoadCondition.UNKNOWN
    restriction_codes: list[str] = Field(default_factory=list)
    explanation: str | None = None
    provenance: DataProvenance = DataProvenance.AI_INFERRED
    verification_status: VerificationStatus = VerificationStatus.UNVERIFIED
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    evidence_timestamp: datetime | None = None
    freshness_status: Literal["fresh", "aging", "stale", "unknown"] = "unknown"


class NearestSegmentMatch(BaseModel):
    """Result of snapping a WGS84 coordinate to the nearest road segment."""

    model_config = ConfigDict(extra="forbid")

    segment_id: str
    snapped_point: GeoJSONPoint
    distance_m: float = Field(..., ge=0.0, description="Snap offset in metres.")
    fraction_along_segment: float = Field(..., ge=0.0, le=1.0)


class RouteCalculationRequest(BaseModel):
    """Input payload for shortest or vehicle-aware route calculation."""

    model_config = ConfigDict(extra="forbid")

    origin: GeoJSONPoint
    destination: GeoJSONPoint
    vehicle: VehicleCategory
    scenario: SimulationScenario = SimulationScenario.NORMAL
    max_alternatives: int = Field(default=2, ge=0, le=5)
    avoid_segment_ids: list[str] = Field(default_factory=list)
    requested_at: datetime | None = None


class AlternativeRoute(BaseModel):
    """Secondary route option differing from the primary route."""

    model_config = ConfigDict(extra="forbid")

    route_id: str
    rank: int = Field(..., ge=1)
    segment_ids: list[str]
    geometry: GeoJSONLineString
    total_distance_m: float = Field(..., ge=0.0)
    cost_score: float = Field(..., ge=0.0)
    condition_summary: dict[str, int] = Field(default_factory=dict)
    uncertainty_flags: list[str] = Field(default_factory=list)
    similarity_ratio: float | None = Field(default=None, ge=0.0, le=1.0)
    explanation: str | None = None


class RouteCalculationResponse(BaseModel):
    """Successful route calculation output containing valid GeoJSON geometry."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["route_found"] = "route_found"
    vehicle: VehicleCategory
    scenario: SimulationScenario
    is_simulated: bool = Field(
        default=False,
        description="True when generated under a simulation scenario, not live data.",
    )
    origin_snap: NearestSegmentMatch
    destination_snap: NearestSegmentMatch
    segment_ids: list[str]
    geometry: GeoJSONLineString
    total_distance_m: float = Field(..., ge=0.0)
    cost_score: float = Field(..., ge=0.0)
    alternatives: list[AlternativeRoute] = Field(default_factory=list)
    condition_summary: dict[str, int] = Field(default_factory=dict)
    uncertainty_flags: list[str] = Field(default_factory=list)
    computed_at: datetime


class NoSupportedRouteResponse(BaseModel):
    """Structured response when no supported route exists for the requested vehicle."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["no_supported_route"] = "no_supported_route"
    vehicle: VehicleCategory
    scenario: SimulationScenario
    is_simulated: bool = False
    reason_code: Literal[
        "disconnected_network",
        "confirmed_closures",
        "vehicle_unsuitable",
        "snap_failed",
        "insufficient_evidence",
    ]
    message: str
    blocking_segment_ids: list[str] = Field(default_factory=list)
    handover_point_available: bool = False
    computed_at: datetime


class SimulationRequest(BaseModel):
    """Input payload for the Monsoon Reachability Simulator."""

    model_config = ConfigDict(extra="forbid")

    scenario: SimulationScenario
    vehicle: VehicleCategory
    affected_segment_ids: list[str] = Field(default_factory=list)
    custom_closed_segment_ids: list[str] = Field(default_factory=list)
    parameters: dict[str, Any] = Field(default_factory=dict)
    requested_at: datetime | None = None


class SimulationResponse(BaseModel):
    """Output payload of a scenario simulation (strictly separate from live data)."""

    model_config = ConfigDict(extra="forbid")

    simulation_id: str
    scenario: SimulationScenario
    vehicle: VehicleCategory
    provenance: Literal["simulated"] = "simulated"
    affected_segment_ids: list[str] = Field(default_factory=list)
    closed_segment_ids: list[str] = Field(default_factory=list)
    connected_component_count: int = Field(..., ge=0)
    isolated_node_ids: list[str] = Field(default_factory=list)
    unreachable_facility_ids: list[str] = Field(default_factory=list)
    summary: dict[str, Any] = Field(default_factory=dict)
    simulated_at: datetime


class HandoverPointResult(BaseModel):
    """Furthest reachable transition point for emergency vehicle handover."""

    model_config = ConfigDict(extra="forbid")

    found: bool
    node_id: str | None = None
    segment_id: str | None = None
    location: GeoJSONPoint | None = None
    primary_vehicle: VehicleCategory
    suggested_secondary_vehicle: VehicleCategory | None = None
    remaining_distance_m: float | None = Field(default=None, ge=0.0)
    reason: str
    is_simulated: bool = False
    computed_at: datetime


class BottleneckAnalysisResult(BaseModel):
    """Network vulnerability, articulation points, and critical bridge segments."""

    model_config = ConfigDict(extra="forbid")

    scenario: SimulationScenario = SimulationScenario.NORMAL
    is_simulated: bool = False
    connected_component_count: int = Field(..., ge=0)
    critical_segment_ids: list[str] = Field(default_factory=list)
    critical_node_ids: list[str] = Field(default_factory=list)
    isolated_facility_ids: list[str] = Field(default_factory=list)
    vulnerability_notes: dict[str, Any] = Field(default_factory=dict)
    computed_at: datetime


@runtime_checkable
class RoadNetworkGraph(Protocol):
    """Structural handle wrapping the internal road network graph object."""

    @property
    def node_count(self) -> int: ...

    @property
    def edge_count(self) -> int: ...


@runtime_checkable
class RoutingEngineProtocol(Protocol):
    """Planned public interface for Member 4's routing and GIS algorithms.

    Method implementations will be introduced across Phases 3–7.
    """

    def build_road_graph(
        self,
        nodes: Sequence[RoadNode],
        segments: Sequence[RoadSegment],
    ) -> RoadNetworkGraph:
        """Build and validate a routing graph from road nodes and segments."""
        ...

    def find_nearest_segment(
        self,
        graph: RoadNetworkGraph,
        point: GeoJSONPoint,
        *,
        max_distance_m: float | None = None,
    ) -> NearestSegmentMatch:
        """Snap a WGS84 point onto the closest road segment in the graph."""
        ...

    def calculate_shortest_route(
        self,
        graph: RoadNetworkGraph,
        origin: GeoJSONPoint,
        destination: GeoJSONPoint,
    ) -> RouteCalculationResponse | NoSupportedRouteResponse:
        """Compute baseline distance-weighted shortest path (Dijkstra / A*)."""
        ...

    def calculate_vehicle_route(
        self,
        graph: RoadNetworkGraph,
        request: RouteCalculationRequest,
        suitability: Sequence[VehicleSuitabilityAssessment] = (),
    ) -> RouteCalculationResponse | NoSupportedRouteResponse:
        """Compute a vehicle-aware route incorporating evidence and closures."""
        ...

    def calculate_alternative_routes(
        self,
        graph: RoadNetworkGraph,
        request: RouteCalculationRequest,
        suitability: Sequence[VehicleSuitabilityAssessment] = (),
    ) -> list[AlternativeRoute]:
        """Compute distinct alternative routes for resilience and comparison."""
        ...

    def simulate_monsoon(
        self,
        graph: RoadNetworkGraph,
        request: SimulationRequest,
        *,
        facility_node_ids: Sequence[str] = (),
    ) -> SimulationResponse:
        """Apply non-destructive scenario overlays and measure connectivity impact."""
        ...

    def find_handover_point(
        self,
        graph: RoadNetworkGraph,
        request: RouteCalculationRequest,
        suitability: Sequence[VehicleSuitabilityAssessment] = (),
    ) -> HandoverPointResult:
        """Identify the furthest reachable handover point when full access fails."""
        ...

    def analyse_bottlenecks(
        self,
        graph: RoadNetworkGraph,
        *,
        scenario: SimulationScenario = SimulationScenario.NORMAL,
        facility_node_ids: Sequence[str] = (),
        closed_segment_ids: Sequence[str] = (),
    ) -> BottleneckAnalysisResult:
        """Identify critical bridges, articulation nodes, and vulnerable components."""
        ...
