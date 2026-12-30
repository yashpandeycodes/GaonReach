"""Scenario validity and demonstration outcome tests (Demos A–F)."""

from __future__ import annotations

from app.routing.data_generation.validation import validate_demonstrations
from app.routing.dataset_loader import load_complete_network, load_scenario

SCENARIO_NAMES = (
    "normal",
    "heavy_rain",
    "localized_waterlogging",
    "bridge_closure",
    "restricted_final_lane",
)


def test_all_scenarios_reference_valid_road_segments() -> None:
    net = load_complete_network()
    valid_road_ids = {f["properties"]["id"] for f in net["roads"]["features"]}
    for name in SCENARIO_NAMES:
        sc = load_scenario(name)
        assert sc["is_simulation"] is True
        assert sc["provenance"] == "simulated"
        for aff in sc["affected_segments"]:
            assert aff["segment_id"] in valid_road_ids


def test_all_demonstrations_pass_and_baseline_immutable() -> None:
    net = load_complete_network()
    scenarios = {name: load_scenario(name) for name in SCENARIO_NAMES}
    res = validate_demonstrations(
        net["nodes"],
        net["roads"],
        net["facilities"],
        net["residential_access"],
        scenarios,
    )

    assert res["demo_a_narrow_lane_vs_bypass"]["passed"] is True
    assert res["demo_a_narrow_lane_vs_bypass"]["bypass_distance_diff_m"] > 0

    assert res["demo_b_monsoon_rerouting"]["passed"] is True
    assert res["demo_b_monsoon_rerouting"]["detour_distance_diff_m"] > 0

    assert res["demo_c_disconnected_cluster"]["passed"] is True
    assert len(res["demo_c_disconnected_cluster"]["disconnected_residential_ids"]) >= 2
    assert "F-007" in res["demo_c_disconnected_cluster"]["disconnected_facility_ids"]

    assert res["demo_d_handover_candidate"]["passed"] is True
    assert res["demo_d_handover_candidate"]["handover_reachable"] is True
    assert res["demo_d_handover_candidate"]["final_destination_isolated"] is True

    assert res["demo_e_infrastructure_prioritisation"]["passed"] is True
    assert res["baseline_graph_immutable"] is True
