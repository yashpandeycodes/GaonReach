"""Tests for route_diversity.py."""

from __future__ import annotations

import pytest

from app.routing.route_diversity import DiversityConfig, compute_route_overlap


def test_identical_disjoint_and_opposite_direction_overlap() -> None:
    lengths = {"S-1": 100.0, "S-2": 200.0, "S-3": 150.0, "S-4": 250.0}

    same = compute_route_overlap(["S-1", "S-2"], ["S-1", "S-2"], lengths)
    assert same["overlap_ratio"] == 1.0
    assert same["diversity_score"] == 0.0
    assert same["shared_length_m"] == 300.0

    # Opposite traversal order shares the same physical segment IDs
    opp = compute_route_overlap(["S-1", "S-2"], ["S-2", "S-1"], lengths)
    assert opp["overlap_ratio"] == 1.0

    disjoint = compute_route_overlap(["S-1", "S-2"], ["S-3", "S-4"], lengths)
    assert disjoint["overlap_ratio"] == 0.0
    assert disjoint["diversity_score"] == 1.0
    assert disjoint["shared_length_m"] == 0.0

    partial = compute_route_overlap(["S-1", "S-2"], ["S-1", "S-3"], lengths)
    # min(300, 250) = 250; shared = 100 -> 0.4
    assert partial["shared_length_m"] == 100.0
    assert partial["overlap_ratio"] == 0.4
    assert partial["diversity_score"] == 0.6


def test_zero_length_and_invalid_config() -> None:
    res = compute_route_overlap([], [], {})
    assert res["overlap_ratio"] == 1.0
    assert res["diversity_score"] == 0.0

    with pytest.raises(ValueError):
        DiversityConfig(max_overlap_ratio=1.5)
    with pytest.raises(ValueError):
        DiversityConfig(max_detour_factor=0.8)
