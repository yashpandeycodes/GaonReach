"""Canonical export and registration of all GaonReach ORM models on Base.metadata."""

from app.database.base import Base
from app.models.ai_analysis import AIAnalysis
from app.models.enums import (
    AIAnalysisStatus,
    AIAnalysisType,
    DataProvenance,
    FacilityCategory,
    HumanVerificationStatus,
    MediaAttachmentStatus,
    MediaKind,
    NodeType,
    ObservationSourceType,
    ProfileStatus,
    ReportWorkflowStatus,
    RoadCondition,
    RoadSurface,
    RoadType,
    RoutingOutcome,
    SeverityLevel,
    SimulationScenarioType,
    UserRole,
    VehicleCategory,
    VerificationDecision,
)
from app.models.facility import Facility
from app.models.landmark import Landmark
from app.models.profile import Profile
from app.models.report import Report
from app.models.report_media import ReportMedia
from app.models.residential_access import ResidentialAccessPoint
from app.models.road_node import RoadNode
from app.models.road_observation import RoadObservation
from app.models.road_segment import RoadSegment
from app.models.route_history import RouteHistory
from app.models.simulation_history import SimulationHistory
from app.models.verification import Verification
from app.models.village import Village

__all__ = [
    "Base",
    # Models (14 application tables)
    "Profile",
    "Village",
    "RoadNode",
    "RoadSegment",
    "Facility",
    "Landmark",
    "ResidentialAccessPoint",
    "RoadObservation",
    "Report",
    "ReportMedia",
    "AIAnalysis",
    "Verification",
    "RouteHistory",
    "SimulationHistory",
    # Enums
    "UserRole",
    "ProfileStatus",
    "VehicleCategory",
    "RoadCondition",
    "RoadSurface",
    "RoadType",
    "NodeType",
    "FacilityCategory",
    "DataProvenance",
    "HumanVerificationStatus",
    "SeverityLevel",
    "ObservationSourceType",
    "ReportWorkflowStatus",
    "AIAnalysisStatus",
    "AIAnalysisType",
    "MediaKind",
    "MediaAttachmentStatus",
    "VerificationDecision",
    "RoutingOutcome",
    "SimulationScenarioType",
]
