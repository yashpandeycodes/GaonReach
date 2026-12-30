"""Tests for MonsoonSimulator engine, rerouting, bridge closure, and reset isolation."""

from __future__ import annotations

import copy

from app.routing.simulation import MonsoonSimulator


def test_monsoon_detour_and_explicit_closure() -> None:
    sim = MonsoonSimulator.from_dataset()
    normal_r27 = [
        {"segment_id": "R-027", "vehicle": "two_wheeler", "status": "suitable", "condition": "normal"},
        {"segment_id": "R-028", "vehicle": "two_wheeler", "status": "suitable", "condition": "normal"},
    ]
    heavy = sim.simulate(
        origin_node_id="N-001",
        destination_node_id="N-022",
        vehicle="two_wheeler",
        scenario="heavy_rain",
        rainfall_intensity=75,
        assessments=normal_r27,
    )
    assert heavy["is_simulation"] is True
    assert heavy["provenance"] == "simulated"
    assert heavy["baseline"]["route"]["total_distance_m"] == 976.63
    assert heavy["simulated"]["route"]["total_distance_m"] == 1045.26
    assert "R-027" not in heavy["simulated"]["route"]["segment_ids"]
    assert heavy["route_comparison"]["rerouted"] is True

    custom = sim.simulate_custom_closures(
        origin_node_id="N-001",
        destination_node_id="N-022",
        vehicle="two_wheeler",
        closed_segment_ids=["R-027"],
        assessments=normal_r27,
    )
    assert custom["simulated"]["route"]["total_distance_m"] == 1045.26


def test_bridge_closure_disconnection_and_handover_recalculation() -> None:
    sim = MonsoonSimulator.from_dataset()
    bridge = sim.simulate(
        origin_node_id="N-001",
        destination_node_id="N-030",
        vehicle="ambulance",
        scenario="bridge_closure",
        rainfall_intensity=0,
    )
    assert bridge["simulated"]["route"]["status"] == "no_supported_route"
    assert "F-007" in bridge["impact"]["newly_inaccessible_facilities"]
    assert "H-009" in bridge["impact"]["newly_isolated_households"]
    assert bridge["handover"]["status"] == "no_eligible_handover"
    assert bridge["route_comparison"]["access_lost"] is True
    assert bridge["route_comparison"]["additional_distance_m"] is None

    # Direct access lost on R-035 -> handover candidate HP-001 remains reachable
    handover_sim = sim.simulate(
        origin_node_id="N-001",
        destination_node_id="N-027",
        vehicle="ambulance",
        scenario="heavy_rain",
        rainfall_intensity=75,
    )
    assert handover_sim["handover"]["status"] == "handover_candidate_available"
    assert handover_sim["handover"]["handover_candidate"]["candidate_id"] == "HP-001"


def test_non_destructive_reset_and_immutability() -> None:
    sim = MonsoonSimulator.from_dataset()
    snapshot_segments = copy.deepcopy(sim.road_graph.get_physical_segments())

    r_norm_1 = sim.simulate(origin_node_id="N-001", destination_node_id="N-022", vehicle="ambulance", scenario="normal", rainfall_intensity=0)
    sim.simulate(origin_node_id="N-001", destination_node_id="N-022", vehicle="ambulance", scenario="heavy_rain", rainfall_intensity=75)
    sim.simulate(origin_node_id="N-001", destination_node_id="N-030", vehicle="ambulance", scenario="bridge_closure", rainfall_intensity=0)
    sim.simulate_custom_closures(origin_node_id="N-001", destination_node_id="N-022", vehicle="two_wheeler", closed_segment_ids=["R-027", "R-029"])
    r_norm_2 = sim.simulate(origin_node_id="N-001", destination_node_id="N-022", vehicle="ambulance", scenario="normal", rainfall_intensity=0)

    assert r_norm_1["simulated"]["route"]["segment_ids"] == r_norm_2["simulated"]["route"]["segment_ids"]
    assert r_norm_1["simulated"]["accessible_households"] == r_norm_2["simulated"]["accessible_households"]
    assert sim.road_graph.get_physical_segments() == snapshot_segments

    # Zero-distance same-node simulation
    same = sim.simulate(origin_node_id="N-001", destination_node_id="N-001", vehicle="ambulance", scenario="normal", rainfall_intensity=0)
    assert same["simulated"]["route"]["status"] == "same_location"
    assert same["simulated"]["route"]["total_distance_m"] == 0.0
