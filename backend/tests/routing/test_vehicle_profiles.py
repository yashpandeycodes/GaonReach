"""Tests for vehicle_profiles.py."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.routing.constants import VehicleCategory
from app.routing.exceptions import InvalidVehicleError
from app.routing.vehicle_profiles import (
    VehicleProfile,
    build_profile_registry,
    load_vehicle_profiles,
    parse_vehicle_category,
)


def test_load_default_demo_profiles() -> None:
    profiles = load_vehicle_profiles()
    assert set(profiles.keys()) == {
        VehicleCategory.TWO_WHEELER,
        VehicleCategory.CAR,
        VehicleCategory.AMBULANCE,
        VehicleCategory.FIRE_TRUCK,
    }
    assert profiles[VehicleCategory.TWO_WHEELER].required_clearance_width_m == 1.2
    assert profiles[VehicleCategory.CAR].required_clearance_width_m == 2.3
    assert profiles[VehicleCategory.AMBULANCE].required_clearance_width_m == 2.5
    assert profiles[VehicleCategory.FIRE_TRUCK].required_clearance_width_m == 3.5
    assert all(p.is_demo_profile for p in profiles.values())


def test_invalid_width_and_unknown_vehicle_rejected() -> None:
    with pytest.raises(InvalidVehicleError):
        build_profile_registry(
            [
                {
                    "vehicle_id": "v1",
                    "display_name": "Bad",
                    "vehicle_category": "car",
                    "required_clearance_width_m": -1.0,
                }
            ]
        )
    with pytest.raises(InvalidVehicleError):
        parse_vehicle_category("helicopter")


def test_missing_file_and_duplicate_profiles(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_vehicle_profiles(tmp_path / "missing.json")

    p1 = VehicleProfile(
        vehicle_id="dup",
        display_name="Car 1",
        vehicle_category=VehicleCategory.CAR,
        required_clearance_width_m=2.3,
    )
    with pytest.raises(InvalidVehicleError, match="Duplicate"):
        build_profile_registry([p1, p1])

    custom_file = tmp_path / "custom.json"
    custom_file.write_text(
        json.dumps({"profiles": [p1.model_dump(mode="json")]}), encoding="utf-8"
    )
    loaded = load_vehicle_profiles(custom_file)
    assert loaded[VehicleCategory.CAR].vehicle_id == "dup"
