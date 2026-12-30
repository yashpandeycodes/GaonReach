"""Deterministic synthetic village dataset generator package (Member 4)."""

from .geometry_utils import (
    compute_bounding_box,
    compute_geodesic_distance_m,
    compute_linestring_length_m,
    find_unintended_crossings,
    is_valid_wgs84_coord,
)
from .scenario_generator import build_scenarios
from .validation import build_validation_graph, validate_dataset, validate_demonstrations

__all__ = [
    "compute_bounding_box",
    "compute_geodesic_distance_m",
    "compute_linestring_length_m",
    "find_unintended_crossings",
    "is_valid_wgs84_coord",
    "build_scenarios",
    "build_validation_graph",
    "validate_dataset",
    "validate_demonstrations",
]
