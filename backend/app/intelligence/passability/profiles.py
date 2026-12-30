"""Configurable vehicle profiles for explainable passability assessment.

IMPORTANT:
These default thresholds are conservative, configurable placeholders for
demonstration and planning—they are NOT universal engineering standards.
Actual dimensions and clearance vary widely by vehicle model (for example,
compact van ambulances vs large ICU ambulances).
"""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import Field

from ..schemas import IntelligenceBaseModel, VehicleType

SensitivityLevel = Literal["low", "moderate", "high"]


class VehicleProfile(IntelligenceBaseModel):
    """Configurable physical and operational assumptions for one vehicle type."""

    vehicle_type: VehicleType
    label: str
    min_width_meters: Optional[float] = Field(default=None, gt=0.0)
    width_margin_meters: float = Field(default=0.4, ge=0.0)
    max_water_depth_cm: Optional[float] = Field(default=None, ge=0.0)
    mud_sensitivity: SensitivityLevel = "moderate"
    pothole_sensitivity: SensitivityLevel = "moderate"
    allows_unpaved: bool = True
    requires_known_width_for_suitable: bool = False
    notes: str = "Configurable placeholder profile; verify against local vehicle specs."


DEFAULT_VEHICLE_PROFILES: dict[VehicleType, VehicleProfile] = {
    VehicleType.FOOT: VehicleProfile(
        vehicle_type=VehicleType.FOOT,
        label="Pedestrian / On foot",
        min_width_meters=0.8,
        max_water_depth_cm=25.0,
        mud_sensitivity="low",
        pothole_sensitivity="low",
        allows_unpaved=True,
        requires_known_width_for_suitable=False,
        notes="Assumes cautious walking; hidden hazards beneath water remain unsafe.",
    ),
    VehicleType.TWO_WHEELER: VehicleProfile(
        vehicle_type=VehicleType.TWO_WHEELER,
        label="Motorcycle / Two-wheeler",
        min_width_meters=1.2,
        max_water_depth_cm=15.0,
        mud_sensitivity="high",
        pothole_sensitivity="high",
        allows_unpaved=True,
        requires_known_width_for_suitable=False,
        notes="Higher slip risk in mud and hidden potholes under water.",
    ),
    VehicleType.AUTO_RICKSHAW: VehicleProfile(
        vehicle_type=VehicleType.AUTO_RICKSHAW,
        label="Auto-rickshaw",
        min_width_meters=2.0,
        max_water_depth_cm=15.0,
        mud_sensitivity="high",
        pothole_sensitivity="high",
        allows_unpaved=True,
        requires_known_width_for_suitable=True,
        notes="Lower ground clearance and narrower wheelbase stability.",
    ),
    VehicleType.CAR: VehicleProfile(
        vehicle_type=VehicleType.CAR,
        label="Passenger car",
        min_width_meters=2.6,
        max_water_depth_cm=20.0,
        mud_sensitivity="moderate",
        pothole_sensitivity="moderate",
        allows_unpaved=True,
        requires_known_width_for_suitable=True,
        notes="Configurable baseline for a standard passenger car.",
    ),
    VehicleType.AMBULANCE: VehicleProfile(
        vehicle_type=VehicleType.AMBULANCE,
        label="Ambulance (configurable baseline)",
        min_width_meters=3.0,
        max_water_depth_cm=20.0,
        mud_sensitivity="high",
        pothole_sensitivity="high",
        allows_unpaved=True,
        requires_known_width_for_suitable=True,
        notes="Ambulance sizes vary (van vs larger chassis); configure per fleet.",
    ),
    VehicleType.TRACTOR: VehicleProfile(
        vehicle_type=VehicleType.TRACTOR,
        label="Tractor / Utility vehicle",
        min_width_meters=2.8,
        max_water_depth_cm=35.0,
        mud_sensitivity="low",
        pothole_sensitivity="low",
        allows_unpaved=True,
        requires_known_width_for_suitable=True,
        notes="Higher ground clearance assumed; local slope/soft soil still pose risk.",
    ),
    VehicleType.TRUCK: VehicleProfile(
        vehicle_type=VehicleType.TRUCK,
        label="Larger emergency / service vehicle",
        min_width_meters=3.5,
        max_water_depth_cm=30.0,
        mud_sensitivity="moderate",
        pothole_sensitivity="moderate",
        allows_unpaved=False,
        requires_known_width_for_suitable=True,
        notes="Heavy vehicles risk sinking on soft/unpaved or eroded rural edges.",
    ),
}
