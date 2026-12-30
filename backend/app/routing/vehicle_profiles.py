"""Configurable vehicle profile registry and validation.

All default thresholds are **synthetic demonstration values** loaded from
``datasets/gis/synthetic/vehicle_profiles.json`` and are not official
engineering standards or field-validated safety guarantees.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Sequence

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .constants import VehicleCategory
from .exceptions import InvalidVehicleError

DEFAULT_VEHICLE_PROFILES_PATH = (
    Path(__file__).resolve().parents[3]
    / "datasets"
    / "gis"
    / "synthetic"
    / "vehicle_profiles.json"
)


class VehicleProfile(BaseModel):
    """Configurable vehicle physical & surface clearance profile."""

    model_config = ConfigDict(extra="forbid")

    vehicle_id: str = Field(..., min_length=1)
    display_name: str = Field(..., min_length=1)
    vehicle_category: VehicleCategory
    required_clearance_width_m: float = Field(
        ...,
        gt=0.0,
        description="Configurable clearance threshold in metres (demo config only).",
    )
    supported_surface_categories: list[str] = Field(default_factory=list)
    restriction_policy: str = "standard_demo"
    description: str = ""
    configuration_source: str = "synthetic_demo_config"
    is_demo_profile: bool = True

    @field_validator("required_clearance_width_m")
    @classmethod
    def _validate_finite_width(cls, value: float) -> float:
        if not math.isfinite(value) or value <= 0.0:
            raise ValueError("required_clearance_width_m must be finite and > 0.")
        return float(value)


def parse_vehicle_category(vehicle: VehicleCategory | str) -> VehicleCategory:
    """Validate and normalize a vehicle identifier into ``VehicleCategory``."""
    if isinstance(vehicle, VehicleCategory):
        return vehicle
    normalized = str(vehicle).strip().lower()
    try:
        return VehicleCategory(normalized)
    except ValueError as exc:
        raise InvalidVehicleError(
            f"Unsupported vehicle category '{vehicle}'. "
            f"Supported: {[v.value for v in VehicleCategory]}.",
            details={"vehicle": vehicle},
        ) from exc


def load_vehicle_profiles(
    path: Path | str | None = None,
) -> dict[VehicleCategory, VehicleProfile]:
    """Load and validate vehicle profiles from JSON into a category-keyed dict."""
    target = Path(path) if path is not None else DEFAULT_VEHICLE_PROFILES_PATH
    if not target.is_file():
        raise FileNotFoundError(f"Vehicle profiles configuration not found: {target}")

    try:
        payload = json.loads(target.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise InvalidVehicleError(
            f"Invalid JSON in vehicle profiles file: {target.name}",
            details={"error": str(exc)},
        ) from exc

    raw_profiles = payload.get("profiles") if isinstance(payload, dict) else None
    if not isinstance(raw_profiles, list) or not raw_profiles:
        raise InvalidVehicleError("Vehicle profiles JSON must contain a non-empty 'profiles' list.")

    return build_profile_registry(raw_profiles)


def build_profile_registry(
    raw_profiles: Sequence[VehicleProfile | dict[str, Any]],
) -> dict[VehicleCategory, VehicleProfile]:
    """Validate a sequence of profiles and reject duplicate IDs/categories."""
    registry: dict[VehicleCategory, VehicleProfile] = {}
    seen_ids: set[str] = set()

    for item in raw_profiles:
        try:
            profile = (
                item
                if isinstance(item, VehicleProfile)
                else VehicleProfile.model_validate(item)
            )
        except Exception as exc:
            raise InvalidVehicleError(
                f"Invalid vehicle profile entry: {exc}",
                details={"entry": str(item)},
            ) from exc

        if profile.vehicle_id in seen_ids:
            raise InvalidVehicleError(
                f"Duplicate vehicle_id '{profile.vehicle_id}' in vehicle profiles."
            )
        if profile.vehicle_category in registry:
            raise InvalidVehicleError(
                f"Duplicate vehicle_category '{profile.vehicle_category.value}' in vehicle profiles."
            )
        seen_ids.add(profile.vehicle_id)
        registry[profile.vehicle_category] = profile

    return registry
