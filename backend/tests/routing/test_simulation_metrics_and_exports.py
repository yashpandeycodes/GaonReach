"""Tests for accessibility metrics, shared-node facilities, GeoJSON overlays, and exports."""

from __future__ import annotations

import json
from pathlib import Path

from app.routing.simulation import MonsoonSimulator, compute_accessibility_metrics


def test_accessibility_metrics_and_zero_denominator() -> None:
    zero = compute_accessibility_metrics(
        baseline_reach={"reachable_residential_ids": [], "reachable_facility_ids": []},
        simulated_reach={"reachable_residential_ids": [], "reachable_facility_ids": []},
        total_residential=0,
        total_facilities=0,
        total_physical_segments=0,
        restricted_physical_segments=0,
        baseline_distance_m=None,
        simulated_distance_m=None,
    )
    assert zero["baseline_residential_accessibility_pct"] is None
    assert zero["physical_road_restriction_pct"] is None


def test_shared_node_facilities_and_health_centre_origin() -> None:
    sim = MonsoonSimulator.from_dataset()
    # F-004 (Community Centre) and F-006 (Anganwadi Centre) both share N-022;
    # closing R-029 and R-027/R-030 isolates N-022 and counts both facilities.
    res = sim.simulate_custom_closures(
        origin_node_id="N-001",
        destination_node_id="N-011",
        vehicle="ambulance",
        closed_segment_ids=["R-027", "R-029", "R-030"],
    )
    assert "F-004" in res["impact"]["newly_inaccessible_facilities"]
    assert "F-006" in res["impact"]["newly_inaccessible_facilities"]

    # Health centre origin (N-011) analysis
    phc_impact = sim.analyse_village_impact(
        origin_node_id="N-011",
        vehicle="two_wheeler",
        scenario="bridge_closure",
        rainfall_intensity=0,
    )
    assert "H-009" in phc_impact["impact"]["newly_isolated_households"]


def test_geojson_overlays_and_exported_suite() -> None:
    sim = MonsoonSimulator.from_dataset()
    res = sim.simulate(
        origin_node_id="N-001",
        destination_node_id="N-030",
        vehicle="ambulance",
        scenario="bridge_closure",
        rainfall_intensity=0,
    )
    overlays = sim.export_geojson(res)
    assert overlays["affected_segments_geojson"]["type"] == "FeatureCollection"
    assert len(overlays["affected_segments_geojson"]["features"]) >= 1
    assert overlays["isolated_facilities_geojson"]["features"][0]["properties"]["is_simulated"] is True
    json.dumps(overlays)

    export_dir = (
        Path(__file__).resolve().parents[3]
        / "datasets"
        / "gis"
        / "processed"
        / "simulations"
    )
    for fname in (
        "normal.json",
        "heavy_rain.json",
        "extreme_rain.json",
        "bridge_closure.json",
        "localized_waterlogging.json",
        "vehicle_comparison.json",
        "rainfall_comparison.json",
        "simulation_summary.json",
    ):
        assert (export_dir / fname).is_file(), f"Missing exported simulation file: {fname}"
