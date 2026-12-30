"""Proposed identifiers and shared constants for GaonReach routing.

IMPORTANT:
All identifiers defined here are *proposed* lowercase machine-readable values
pending formal agreement with Member 2 (backend/database contracts) and
Member 3 (AI/ML suitability output contracts). See
``docs/routing/DATA_CONTRACT_PROPOSAL.md`` for full schema proposals.

No arbitrary vehicle dimension thresholds, ground-clearance limits, or
unverified safety cutoffs are defined in this module. Passability decisions
must come from explicit evidence, verified road attributes, confirmed
closures, or Member 3 suitability assessments.
"""

from enum import StrEnum
from typing import Final

# Geospatial conventions
DEFAULT_COORDINATE_CRS: Final[str] = "EPSG:4326"  # WGS84 [longitude, latitude]
DISTANCE_UNIT: Final[str] = "metres"


class VehicleCategory(StrEnum):
    """Proposed demonstration vehicle categories (machine-readable)."""

    AMBULANCE = "ambulance"
    CAR = "car"
    TWO_WHEELER = "two_wheeler"
    FIRE_TRUCK = "fire_truck"


class SimulationScenario(StrEnum):
    """Proposed Monsoon Reachability Simulator scenario identifiers."""

    NORMAL = "normal"
    HEAVY_RAIN = "heavy_rain"
    WATERLOGGING = "waterlogging"
    CUSTOM_CLOSURE = "custom_closure"


class RoadCondition(StrEnum):
    """Proposed road-condition category identifiers."""

    NORMAL = "normal"
    POTHOLES = "potholes"
    DAMAGED = "damaged"
    MUDDY = "muddy"
    WATERLOGGING = "waterlogging"
    OBSTRUCTION = "obstruction"
    UNKNOWN = "unknown"


class DataProvenance(StrEnum):
    """Distinguishes observed, simulated, AI-inferred, and verified records."""

    OBSERVED = "observed"
    SIMULATED = "simulated"
    AI_INFERRED = "ai_inferred"
    VERIFIED = "verified"
    SYNTHETIC = "synthetic"
    UNKNOWN = "unknown"


class VerificationStatus(StrEnum):
    """Verification state for road conditions, attributes, and closures."""

    UNVERIFIED = "unverified"
    PENDING_REVIEW = "pending_review"
    COMMUNITY_REPORTED = "community_reported"
    CONFIRMED = "confirmed"
    DISPUTED = "disputed"


PROPOSED_VEHICLES: Final[frozenset[str]] = frozenset(v.value for v in VehicleCategory)
PROPOSED_SIMULATION_SCENARIOS: Final[frozenset[str]] = frozenset(
    s.value for s in SimulationScenario
)
PROPOSED_ROAD_CONDITIONS: Final[frozenset[str]] = frozenset(
    c.value for c in RoadCondition
)
