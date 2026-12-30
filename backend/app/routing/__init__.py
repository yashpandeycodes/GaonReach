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
from .graph_builder import (
    RoadGraphBuilder,
    VillageRoadGraph,
    build_graph_from_dataset,
    build_road_graph,
)
from .graph_validation import compute_graph_statistics, validate_road_graph
from .route_geometry import build_route_geometry
from .route_metrics import compute_route_metrics
from .route_serialization import to_frontend_route_overlay
from .access_boundary import detect_access_boundary
from .accessibility_analysis import AccessibilityStatus, analyse_accessibility
from .alternatives import calculate_alternative_routes
from .constraint_engine import (
    ConstraintClassification,
    ReasonCode,
    SegmentConstraintDecision,
    evaluate_segment_constraint,
)
from .edge_cost import compute_edge_cost_breakdown
from .handover import find_handover_point, load_handover_candidates
from .reachability import (
    analyze_reachability,
    get_reachable_facilities,
    get_reachable_nodes,
    get_reachable_residential_points,
    get_unreachable_nodes,
)
from .route_comparison import compare_routes, compare_vehicles
from .route_diversity import DiversityConfig, compute_route_overlap
from .route_explanation import build_vehicle_route_explanation
from .route_ranking import rank_and_enrich_alternatives
from .routing_engine import RoutingEngine
from .routing_policy import CostWeightsConfig, RoutingPolicy, parse_routing_policy
from .shortest_path import calculate_shortest_path
from .simulation import MonsoonSimulator
from .spatial_matching import (
    DEFAULT_MAX_SNAP_DISTANCE_M,
    find_nearest_node,
    find_nearest_segment,
    snap_location_to_network,
)
from .suitability_adapter import (
    MockSuitabilityProvider,
    NormalizedSuitability,
    normalize_suitability_assessments,
)
from .vehicle_profiles import (
    VehicleProfile,
    build_profile_registry,
    load_vehicle_profiles,
    parse_vehicle_category,
)
from .vehicle_routing import calculate_vehicle_route

__version__ = "0.5.0"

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
    # Phase 3 routing engine
    "VillageRoadGraph",
    "RoadGraphBuilder",
    "build_road_graph",
    "build_graph_from_dataset",
    "validate_road_graph",
    "compute_graph_statistics",
    "DEFAULT_MAX_SNAP_DISTANCE_M",
    "find_nearest_node",
    "find_nearest_segment",
    "snap_location_to_network",
    "build_route_geometry",
    "compute_route_metrics",
    "calculate_shortest_path",
    "to_frontend_route_overlay",
    "RoutingEngine",
    # Phase 4 vehicle-aware routing
    "RoutingPolicy",
    "CostWeightsConfig",
    "parse_routing_policy",
    "VehicleProfile",
    "load_vehicle_profiles",
    "build_profile_registry",
    "parse_vehicle_category",
    "NormalizedSuitability",
    "MockSuitabilityProvider",
    "normalize_suitability_assessments",
    "ConstraintClassification",
    "ReasonCode",
    "SegmentConstraintDecision",
    "evaluate_segment_constraint",
    "compute_edge_cost_breakdown",
    "build_vehicle_route_explanation",
    "calculate_vehicle_route",
    "compare_routes",
    "compare_vehicles",
    # Phase 5 alternatives & handover intelligence
    "DiversityConfig",
    "compute_route_overlap",
    "rank_and_enrich_alternatives",
    "calculate_alternative_routes",
    "analyze_reachability",
    "get_reachable_nodes",
    "get_unreachable_nodes",
    "get_reachable_facilities",
    "get_reachable_residential_points",
    "detect_access_boundary",
    "load_handover_candidates",
    "find_handover_point",
    "AccessibilityStatus",
    "analyse_accessibility",
    # Phase 6 monsoon simulator
    "MonsoonSimulator",
]
