"""GaonReach routing and geospatial analysis package (Member 4).

This package provides the foundational constants, exceptions, and interface
definitions for road-graph construction, vehicle-aware routing, monsoon
reachability simulation, emergency handover point detection, and
infrastructure bottleneck analysis.

Phase 0 establishes package boundaries and proposed contracts only.
Algorithm implementations will be added in subsequent development phases.
"""

from .constants import (
    DEFAULT_COORDINATE_CRS,
    DISTANCE_UNIT,
    PROPOSED_ROAD_CONDITIONS,
    PROPOSED_SIMULATION_SCENARIOS,
    PROPOSED_VEHICLES,
    DataProvenance,
    RoadCondition,
    SimulationScenario,
    VehicleCategory,
    VerificationStatus,
)
from .exceptions import (
    InvalidCoordinateError,
    InvalidNetworkError,
    InvalidScenarioError,
    InvalidVehicleError,
    RoadSegmentNotFoundError,
    RoutingError,
)
from .interfaces import (
    AlternativeRoute,
    BottleneckAnalysisResult,
    Coordinate,
    GeoJSONLineString,
    GeoJSONPoint,
    HandoverPointResult,
    NearestSegmentMatch,
    NoSupportedRouteResponse,
    RoadNetworkGraph,
    RoadNode,
    RoadSegment,
    RouteCalculationRequest,
    RouteCalculationResponse,
    RoutingEngineProtocol,
    SimulationRequest,
    SimulationResponse,
    VehicleSuitabilityAssessment,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    # Constants & enums
    "DEFAULT_COORDINATE_CRS",
    "DISTANCE_UNIT",
    "PROPOSED_VEHICLES",
    "PROPOSED_SIMULATION_SCENARIOS",
    "PROPOSED_ROAD_CONDITIONS",
    "VehicleCategory",
    "SimulationScenario",
    "RoadCondition",
    "DataProvenance",
    "VerificationStatus",
    # Exceptions
    "RoutingError",
    "InvalidNetworkError",
    "InvalidCoordinateError",
    "RoadSegmentNotFoundError",
    "InvalidVehicleError",
    "InvalidScenarioError",
    # Data structures & protocols
    "Coordinate",
    "GeoJSONPoint",
    "GeoJSONLineString",
    "RoadNode",
    "RoadSegment",
    "VehicleSuitabilityAssessment",
    "NearestSegmentMatch",
    "RouteCalculationRequest",
    "AlternativeRoute",
    "RouteCalculationResponse",
    "NoSupportedRouteResponse",
    "SimulationRequest",
    "SimulationResponse",
    "HandoverPointResult",
    "BottleneckAnalysisResult",
    "RoadNetworkGraph",
    "RoutingEngineProtocol",
]
