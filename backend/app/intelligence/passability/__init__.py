"""Explainable vehicle-specific passability assessment module."""

from .engine import (
    PASSABILITY_DISCLAIMER,
    RuleBasedPassabilityAssessor,
    export_segment_suitability,
)
from .profiles import DEFAULT_VEHICLE_PROFILES, VehicleProfile

__all__ = [
    "RuleBasedPassabilityAssessor",
    "PASSABILITY_DISCLAIMER",
    "export_segment_suitability",
    "VehicleProfile",
    "DEFAULT_VEHICLE_PROFILES",
]
