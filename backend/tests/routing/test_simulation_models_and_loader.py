"""Tests for Phase 6 simulation models, scenario loader, vulnerability, and transitions."""

from __future__ import annotations

import math

import pytest
from pydantic import ValidationError

from app.routing.exceptions import InvalidScenarioError, InvalidVehicleError, RoadSegmentNotFoundError
from app.routing.simulation import (
    MonsoonSimulationRequest,
    MonsoonSimulator,
    TemporarySegmentState,
    compute_segment_vulnerability,
    evaluate_condition_transition,
    load_scenario_definition,
    load_simulation_config,
)
from app.routing.simulation.rainfall_model import STATE_SEVERITY_ORDER


def test_scenario_loader_and_request_validation() -> None:
    cfg = load_simulation_config()
    assert cfg["is_simulation"] is True
    for name in (
        "normal",
        "light_rain",
        "moderate_rain",
        "heavy_rain",
        "extreme_rain",
        "localized_waterlogging",
        "bridge_closure",
        "restricted_final_lane",
        "custom_closure",
    ):
        sc = load_scenario_definition(name, sim_config=cfg)
        assert sc["is_simulation"] is True

    with pytest.raises(InvalidScenarioError):
        load_scenario_definition("nonexistent_scenario")

    for bad_intensity in (-1.0, 105.0, math.nan, math.inf):
        with pytest.raises(ValidationError):
            MonsoonSimulationRequest(
                origin_node_id="N-001",
                destination_node_id="N-022",
                rainfall_intensity=bad_intensity,
            )

    with pytest.raises(ValidationError):
        MonsoonSimulationRequest(
            origin_node_id="N-001",
            destination_node_id="N-022",
            excluded_segment_ids=["R-027", "R-027"],
        )


def test_vulnerability_bounds_monotonicity_and_missing_attributes() -> None:
    cfg = load_simulation_config()
    weights = cfg["vulnerability_weights"]
    thresholds = cfg["transition_thresholds"]

    seg_wl = {
        "segment_id": "R-027",
        "waterlogging_prone": True,
        "drainage_quality": "poor",
        "surface": "gravel",
        "condition": "waterlogging",
    }
    prev_rank = -1
    for intensity in (0, 25, 50, 75, 100):
        vuln = compute_segment_vulnerability(seg_wl, rainfall_intensity=intensity, weights=weights)
        assert 0.0 <= vuln.vulnerability_index <= 100.0
        assert 0.0 <= vuln.scenario_impact_index <= 100.0
        st = evaluate_condition_transition(
            seg_wl,
            vulnerability=vuln,
            rainfall_intensity=intensity,
            thresholds=thresholds,
        )
        rank = STATE_SEVERITY_ORDER[TemporarySegmentState(st["temporary_state"])]
        assert rank >= prev_rank
        prev_rank = rank

    # Unknown attributes flagged and remain visible
    seg_unk = {"segment_id": "R-UNK", "waterlogging_prone": False, "drainage_quality": None, "surface": None, "condition": "unknown"}
    v_unk = compute_segment_vulnerability(seg_unk, rainfall_intensity=0, weights=weights)
    assert v_unk.has_missing_attributes is True
    st_unk = evaluate_condition_transition(seg_unk, vulnerability=v_unk, rainfall_intensity=0, thresholds=thresholds)
    assert st_unk["temporary_state"] == TemporarySegmentState.INSUFFICIENT_INFORMATION.value


def test_simulator_error_handling() -> None:
    sim = MonsoonSimulator.from_dataset()
    with pytest.raises(InvalidScenarioError):
        sim.simulate(origin_node_id="N-001", destination_node_id="N-022", village_id="V-999")
    with pytest.raises(InvalidVehicleError):
        sim.simulate(origin_node_id="N-001", destination_node_id="N-022", vehicle="helicopter")
    with pytest.raises(RoadSegmentNotFoundError):
        sim.simulate_custom_closures(origin_node_id="N-001", destination_node_id="N-022", closed_segment_ids=["R-999"])
