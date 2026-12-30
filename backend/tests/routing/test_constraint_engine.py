"""Tests for constraint_engine.py and edge_cost.py."""

from __future__ import annotations

import pytest

from app.routing.constants import VehicleCategory
from app.routing.constraint_engine import (
    ConstraintClassification,
    ReasonCode,
    evaluate_segment_constraint,
)
from app.routing.edge_cost import compute_edge_cost_breakdown
from app.routing.routing_policy import CostWeightsConfig, RoutingPolicy
from app.routing.suitability_adapter import NormalizedSuitability
from app.routing.vehicle_profiles import load_vehicle_profiles


def test_width_boundary_closure_and_strict_evidence() -> None:
    profiles = load_vehicle_profiles()
    amb = profiles[VehicleCategory.AMBULANCE]  # 2.5 m

    # Exact clearance (2.5 m) is eligible
    exact = evaluate_segment_constraint(
        {"segment_id": "R-EXACT", "width_m": 2.5, "surface": "paved", "condition": "normal"},
        profile=amb,
        policy=RoutingPolicy.VEHICLE_AWARE,
    )
    assert exact.is_traversable is True

    # Below clearance (2.2 m) is excluded
    narrow = evaluate_segment_constraint(
        {"segment_id": "R-NARROW", "width_m": 2.2, "surface": "paved", "condition": "normal"},
        profile=amb,
        policy=RoutingPolicy.VEHICLE_AWARE,
    )
    assert narrow.is_traversable is False
    assert ReasonCode.INSUFFICIENT_WIDTH in narrow.reason_codes

    # Unknown width: caution under VEHICLE_AWARE, rejected under EVIDENCE_STRICT
    unknown_seg = {"segment_id": "R-UNK", "width_m": None, "surface": "paved", "condition": "unknown"}
    dec_va = evaluate_segment_constraint(unknown_seg, profile=amb, policy=RoutingPolicy.VEHICLE_AWARE)
    assert dec_va.is_traversable is True
    assert dec_va.classification == ConstraintClassification.ELIGIBLE_WITH_CAUTION

    dec_strict = evaluate_segment_constraint(unknown_seg, profile=amb, policy=RoutingPolicy.EVIDENCE_STRICT)
    assert dec_strict.is_traversable is False
    assert dec_strict.classification == ConstraintClassification.INSUFFICIENT_EVIDENCE
    assert ReasonCode.INSUFFICIENT_EVIDENCE in dec_strict.reason_codes

    # Conflicting / stale evidence rejected under EVIDENCE_STRICT
    stale_ass = NormalizedSuitability(
        segment_id="R-STALE",
        vehicle=VehicleCategory.AMBULANCE,
        status="suitable",
        freshness_status="stale",
        has_conflict=True,
    )
    dec_stale = evaluate_segment_constraint(
        {"segment_id": "R-STALE", "width_m": 4.0, "surface": "paved", "condition": "normal"},
        profile=amb,
        policy=RoutingPolicy.EVIDENCE_STRICT,
        assessment=stale_ass,
    )
    assert dec_stale.is_traversable is False
    assert ReasonCode.STALE_EVIDENCE in dec_stale.reason_codes
    assert ReasonCode.CONFLICTING_EVIDENCE in dec_stale.reason_codes


def test_edge_cost_model_linear_scaling_and_no_negative_weights() -> None:
    weights = CostWeightsConfig()
    # Splitting a 200 m road into two 100 m segments should yield identical total cost
    seg_200 = {"segment_id": "R-200", "length_m": 200.0, "surface": "gravel", "condition": "potholes"}
    seg_100 = {"segment_id": "R-100", "length_m": 100.0, "surface": "gravel", "condition": "potholes"}
    b200 = compute_edge_cost_breakdown(seg_200, policy=RoutingPolicy.VEHICLE_AWARE, weights=weights)
    b100 = compute_edge_cost_breakdown(seg_100, policy=RoutingPolicy.VEHICLE_AWARE, weights=weights)
    assert b200["total_cost"] == pytest.approx(2 * b100["total_cost"], abs=0.02)
    assert b200["total_cost"] > b200["distance_m"]

    with pytest.raises(ValueError):
        CostWeightsConfig(caution_assessment_penalty_per_100m=-5.0)
