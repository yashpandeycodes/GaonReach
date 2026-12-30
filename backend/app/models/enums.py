"""Centralized database-domain StrEnum definitions and CheckConstraint helpers.

All persisted database values match canonical lowercase API strings from
contracts/schemas/common.schema.json and contracts/integration/ENUMS.md.
Constrained VARCHAR + CHECK constraints are used instead of native PostgreSQL
ENUM types so provisional Member 3/Member 4 enum additions remain easy to migrate.
"""

from __future__ import annotations

from enum import StrEnum

from sqlalchemy import CheckConstraint


class UserRole(StrEnum):
    CITIZEN = "citizen"
    EMERGENCY_RESPONDER = "emergency_responder"
    ADMINISTRATOR = "administrator"


class ProfileStatus(StrEnum):
    ACTIVE = "active"
    PENDING = "pending"
    SUSPENDED = "suspended"


class VehicleCategory(StrEnum):
    AMBULANCE = "ambulance"
    CAR = "car"
    TWO_WHEELER = "two_wheeler"
    FIRE_TRUCK = "fire_truck"


class RoadCondition(StrEnum):
    NORMAL = "normal"
    POTHOLES = "potholes"
    DAMAGED = "damaged"
    MUDDY = "muddy"
    WATERLOGGING = "waterlogging"
    OBSTRUCTION = "obstruction"
    UNKNOWN = "unknown"


class RoadSurface(StrEnum):
    PAVED = "paved"
    CONCRETE = "concrete"
    GRAVEL = "gravel"
    DIRT = "dirt"
    MIXED = "mixed"
    UNKNOWN = "unknown"


class RoadType(StrEnum):
    APPROACH_ROAD = "approach_road"
    MAIN_ROAD = "main_road"
    SECONDARY_ROAD = "secondary_road"
    RESIDENTIAL_LANE = "residential_lane"
    SERVICE_ROAD = "service_road"
    AGRICULTURAL_ROAD = "agricultural_road"
    BRIDGE = "bridge"


class NodeType(StrEnum):
    ENTRANCE = "entrance"
    JUNCTION = "junction"
    RESIDENTIAL_ACCESS = "residential_access"
    FACILITY_ACCESS = "facility_access"
    LANDMARK = "landmark"
    BRIDGE = "bridge"
    DEAD_END = "dead_end"
    HANDOVER_CANDIDATE = "handover_candidate"


class FacilityCategory(StrEnum):
    HEALTH_CENTRE = "health_centre"
    SCHOOL = "school"
    GOVERNMENT_OFFICE = "government_office"
    COMMUNITY_CENTRE = "community_centre"
    MARKET = "market"
    CHILD_CARE = "child_care"
    EMERGENCY_ASSEMBLY = "emergency_assembly"
    WATER_SUPPLY = "water_supply"


class DataProvenance(StrEnum):
    OBSERVED = "observed"
    SIMULATED = "simulated"
    AI_INFERRED = "ai_inferred"
    VERIFIED = "verified"
    SYNTHETIC = "synthetic"
    UNKNOWN = "unknown"


class HumanVerificationStatus(StrEnum):
    UNVERIFIED = "unverified"
    PENDING_REVIEW = "pending_review"
    COMMUNITY_REPORTED = "community_reported"
    SIMULATED_VERIFIED = "simulated_verified"
    CONFIRMED = "confirmed"
    DISPUTED = "disputed"
    REJECTED = "rejected"


class SeverityLevel(StrEnum):
    NONE = "none"
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    CRITICAL = "critical"
    UNKNOWN = "unknown"


class EvidenceFreshness(StrEnum):
    FRESH = "fresh"
    AGING = "aging"
    STALE = "stale"
    UNKNOWN = "unknown"


class ObservationSourceType(StrEnum):
    COMMUNITY_REPORT = "community_report"
    VOICE_REPORT = "voice_report"
    VOICE_REPORT_PLACEHOLDER = "voice_report_placeholder"
    IMAGE_ANALYSIS = "image_analysis"
    FIELD_INSPECTION = "field_inspection"
    HISTORICAL_PLACEHOLDER = "historical_placeholder"


class ReportWorkflowStatus(StrEnum):
    SUBMITTED = "submitted"
    AI_ANALYZING = "ai_analyzing"
    PENDING_VERIFICATION = "pending_verification"
    VERIFIED = "verified"
    REJECTED = "rejected"
    DISPUTED = "disputed"


class AIAnalysisStatus(StrEnum):
    NOT_REQUESTED = "not_requested"
    PENDING = "pending"
    COMPLETED = "completed"
    FAILED = "failed"
    UNAVAILABLE = "unavailable"


class AIAnalysisType(StrEnum):
    VISION = "vision"
    VOICE = "voice"
    PASSABILITY = "passability"
    EVIDENCE_ASSESSMENT = "evidence_assessment"


class MediaKind(StrEnum):
    IMAGE = "image"
    VOICE = "voice"


class MediaAttachmentStatus(StrEnum):
    UNATTACHED = "unattached"
    ATTACHED = "attached"
    EXPIRED = "expired"


class VerificationDecision(StrEnum):
    CONFIRMED = "confirmed"
    REJECTED = "rejected"
    NEEDS_REVIEW = "needs_review"
    DISPUTED = "disputed"


class RoutingOutcome(StrEnum):
    ROUTE_FOUND = "route_found"
    HANDOVER_AVAILABLE = "handover_available"
    NO_FEASIBLE_ROUTE = "no_feasible_route"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"


class SimulationScenarioType(StrEnum):
    """Database storage enum uniting Phase 0B public HTTP and Member 4 simulator types.

    Note: The Phase 0B public HTTP contract (common.schema.json) currently exposes
    only normal, heavy_rain, waterlogging, and custom_closure. Database storage
    retains all 10 distinct values without lossy collapsing while public API
    mapping remains pending teammate confirmation.
    """

    NORMAL = "normal"
    LIGHT_RAIN = "light_rain"
    MODERATE_RAIN = "moderate_rain"
    HEAVY_RAIN = "heavy_rain"
    EXTREME_RAIN = "extreme_rain"
    WATERLOGGING = "waterlogging"
    LOCALIZED_WATERLOGGING = "localized_waterlogging"
    BRIDGE_CLOSURE = "bridge_closure"
    RESTRICTED_FINAL_LANE = "restricted_final_lane"
    CUSTOM_CLOSURE = "custom_closure"


def enum_check_constraint(
    column_name: str,
    enum_cls: type[StrEnum],
    *,
    constraint_name: str | None = None,
    nullable: bool = False,
) -> CheckConstraint:
    """Build a CheckConstraint enforcing exact lowercase StrEnum values."""
    quoted = ", ".join(f"'{member.value}'" for member in enum_cls)
    expr = f"{column_name} IN ({quoted})"
    if nullable:
        expr = f"{column_name} IS NULL OR ({expr})"
    return CheckConstraint(expr, name=constraint_name or f"valid_{column_name}")
