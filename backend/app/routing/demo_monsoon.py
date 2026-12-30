"""CLI demonstration, export generator, and benchmark for Monsoon Reachability Simulator.

Run from repository root:
    python -m backend.app.routing.demo_monsoon
    python -m backend.app.routing.demo_monsoon --scenario heavy_rain --vehicle ambulance --intensity 75
    python -m backend.app.routing.demo_monsoon --close R-027
    python -m backend.app.routing.demo_monsoon --export
"""

from __future__ import annotations

import argparse
import json
import platform
import statistics
import time
from pathlib import Path
from typing import Any

import networkx as nx

from .simulation import MonsoonSimulator
from .simulation.scenario_loader import load_scenario_definition, load_simulation_config
from .simulation.vulnerability import compute_segment_vulnerability

SIMULATIONS_EXPORT_DIR = (
    Path(__file__).resolve().parents[3]
    / "datasets"
    / "gis"
    / "processed"
    / "simulations"
)


def run_benchmark(iterations: int = 20) -> dict[str, Any]:
    """Measure Phase 6 scenario loading, vulnerability, simulation, and comparison timings."""
    sim = MonsoonSimulator.from_dataset()
    sim_cfg = load_simulation_config()
    weights = sim_cfg.get("vulnerability_weights", {})
    segments = sim.road_graph.get_physical_segments()

    # Warm-up
    for _ in range(2):
        sim.simulate(
            origin_node_id="N-001",
            destination_node_id="N-022",
            vehicle="ambulance",
            scenario="heavy_rain",
            rainfall_intensity=75,
        )

    t_load: list[float] = []
    t_vuln: list[float] = []
    t_sim: list[float] = []
    t_veh4: list[float] = []
    t_int5: list[float] = []

    for _ in range(iterations):
        t0 = time.perf_counter()
        load_scenario_definition("heavy_rain")
        t_load.append((time.perf_counter() - t0) * 1000.0)

        t0 = time.perf_counter()
        for seg in segments:
            compute_segment_vulnerability(seg, rainfall_intensity=75, weights=weights)
        t_vuln.append((time.perf_counter() - t0) * 1000.0)

        t0 = time.perf_counter()
        sim.simulate(
            origin_node_id="N-001",
            destination_node_id="N-022",
            vehicle="ambulance",
            scenario="heavy_rain",
            rainfall_intensity=75,
        )
        t_sim.append((time.perf_counter() - t0) * 1000.0)

    for _ in range(5):
        t0 = time.perf_counter()
        sim.compare_vehicle_accessibility(
            origin_node_id="N-001",
            destination_node_id="N-011",
            scenario="heavy_rain",
            rainfall_intensity=75,
        )
        t_veh4.append((time.perf_counter() - t0) * 1000.0)

        t0 = time.perf_counter()
        sim.compare_scenarios(
            origin_node_id="N-001",
            destination_node_id="N-022",
            vehicle="two_wheeler",
        )
        t_int5.append((time.perf_counter() - t0) * 1000.0)

    def _stats(vals: list[float]) -> dict[str, float]:
        return {
            "mean_ms": round(statistics.mean(vals), 3),
            "median_ms": round(statistics.median(vals), 3),
        }

    return {
        "python_version": platform.python_version(),
        "networkx_version": nx.__version__,
        "node_count": sim.road_graph.node_count,
        "physical_road_count": sim.road_graph.physical_segment_count,
        "iterations_single": iterations,
        "iterations_matrix": 5,
        "scenario_config_loading": _stats(t_load),
        "vulnerability_evaluation_48_segments": _stats(t_vuln),
        "complete_simulation_request": _stats(t_sim),
        "four_vehicle_comparison": _stats(t_veh4),
        "five_intensity_comparison": _stats(t_int5),
    }


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, default=str),
        encoding="utf-8",
    )


def build_preview_case_bundle(
    comparison_kind: str,
    rows: list[dict[str, Any]],
) -> dict[str, Any]:
    """Build compact, computed simulation records for the standalone GIS preview."""
    if comparison_kind not in {"rainfall", "vehicle"}:
        raise ValueError("comparison_kind must be 'rainfall' or 'vehicle'.")

    result_fields = (
        "simulation_id",
        "village_id",
        "is_simulation",
        "provenance",
        "scenario",
        "scenario_id",
        "scenario_name",
        "rainfall_intensity",
        "vehicle",
        "policy",
        "origin_node_id",
        "destination_node_id",
        "baseline",
        "simulated",
        "impact",
        "route_comparison",
        "accessibility_metrics",
        "handover",
        "map_overlays",
        "explanations",
        "limitations",
    )
    cases: list[dict[str, Any]] = []
    for row in rows:
        result = row.get("result")
        if not isinstance(result, dict):
            raise ValueError("Comparison row is missing its computed result.")
        cases.append(
            {
                "key": (
                    f"{result['scenario']}_{result['rainfall_intensity']}"
                    if comparison_kind == "rainfall"
                    else str(result["vehicle"])
                ),
                "scenario": result["scenario"],
                "rainfall_intensity": result["rainfall_intensity"],
                "vehicle": result["vehicle"],
                "origin_node_id": result["origin_node_id"],
                "destination_node_id": result["destination_node_id"],
                "result": {field: result[field] for field in result_fields},
            }
        )

    return {
        "schema_version": 1,
        "village_id": "V-001",
        "comparison_kind": comparison_kind,
        "provenance": "simulated",
        "is_synthetic": True,
        "is_simulation": True,
        "cases": cases,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="GaonReach Phase 6 Monsoon Reachability Simulator CLI")
    parser.add_argument("--scenario", default="heavy_rain", help="Scenario name (normal, light_rain, moderate_rain, heavy_rain, extreme_rain, localized_waterlogging, bridge_closure, restricted_final_lane, custom_closure)")
    parser.add_argument("--vehicle", default="ambulance", help="Vehicle category (two_wheeler, car, ambulance, fire_truck)")
    parser.add_argument("--intensity", type=float, default=None, help="Synthetic rainfall intensity index (0-100)")
    parser.add_argument("--origin", default="N-001", help="Origin node ID")
    parser.add_argument("--destination", default="N-022", help="Destination node ID")
    parser.add_argument("--close", nargs="*", default=[], help="Custom road segment IDs to close")
    parser.add_argument("--export", action="store_true", help="Export Phase 6 JSON suite to datasets/gis/processed/simulations/")
    parser.add_argument(
        "--export-preview",
        action="store_true",
        help="Export compact computed rainfall and vehicle cases for the GIS preview.",
    )
    args = parser.parse_args()

    sim = MonsoonSimulator.from_dataset()

    # Interactive / requested single simulation
    single = sim.simulate(
        origin_node_id=args.origin,
        destination_node_id=args.destination,
        vehicle=args.vehicle,
        scenario="custom_closure" if args.close and args.scenario == "heavy_rain" else args.scenario,
        rainfall_intensity=args.intensity,
        excluded_segment_ids=args.close,
    )
    print(f"\n=== Single Simulation ({single['scenario']} | {single['vehicle']} | intensity={single['rainfall_intensity']}) ===")
    print(f"  Baseline:  {single['baseline']['route']['status']} | dist={single['baseline']['route']['total_distance_m']} m | hh={single['baseline']['accessible_households']}/12 | fac={single['baseline']['accessible_facilities']}/8")
    print(f"  Simulated: {single['simulated']['route']['status']} | dist={single['simulated']['route']['total_distance_m']} m | hh={single['simulated']['accessible_households']}/12 | fac={single['simulated']['accessible_facilities']}/8")
    print(f"  Affected: {len(single['impact']['affected_segment_ids'])} | Closed: {len(single['impact']['closed_segment_ids'])} | Newly isolated hh: {single['impact']['newly_isolated_households']} | Newly inaccesible fac: {single['impact']['newly_inaccessible_facilities']}")
    for exp in single["explanations"]:
        print(f"  - {exp}")

    # Demo A: Normal vs Heavy Rain + Explicit R-027 Closure (two_wheeler N-001 -> N-022 with suitable baseline R-027/R-028)
    normal_r27 = [
        {"segment_id": "R-027", "vehicle": "two_wheeler", "status": "suitable", "condition": "normal", "evidence_status": "simulated_verified", "freshness_status": "fresh"},
        {"segment_id": "R-028", "vehicle": "two_wheeler", "status": "suitable", "condition": "normal", "evidence_status": "simulated_verified", "freshness_status": "fresh"},
    ]
    demo_a_heavy = sim.simulate(
        origin_node_id="N-001",
        destination_node_id="N-022",
        vehicle="two_wheeler",
        scenario="heavy_rain",
        rainfall_intensity=75,
        assessments=normal_r27,
    )
    demo_a_explicit = sim.simulate_custom_closures(
        origin_node_id="N-001",
        destination_node_id="N-022",
        vehicle="two_wheeler",
        closed_segment_ids=["R-027"],
        assessments=normal_r27,
    )
    print("\n=== Demo A: Monsoon Detour (N-001 -> N-022, two_wheeler) ===")
    print(f"  Normal baseline: {demo_a_heavy['baseline']['route']['total_distance_m']} m {demo_a_heavy['baseline']['route']['segment_ids']}")
    print(f"  Heavy rain (75): {demo_a_heavy['simulated']['route']['total_distance_m']} m {demo_a_heavy['simulated']['route']['segment_ids']} (rerouted={demo_a_heavy['route_comparison']['rerouted']})")
    print(f"  Explicit R-027:  {demo_a_explicit['simulated']['route']['total_distance_m']} m {demo_a_explicit['simulated']['route']['segment_ids']} (diff={demo_a_explicit['route_comparison']['additional_distance_m']} m)")

    # Demo B: Rainfall Intensity Comparison (0, 25, 50, 75, 100)
    intensity_rows = sim.compare_scenarios(
        origin_node_id="N-001",
        destination_node_id="N-022",
        vehicle="two_wheeler",
        assessments=normal_r27,
    )
    print("\n=== Demo B: Rainfall Intensity Comparison (N-001 -> N-022, two_wheeler) ===")
    print(f"{'Scenario':<16} {'Idx':<5} {'Aff':<4} {'Cls':<4} {'HH':<4} {'Fac':<4} {'Dist (m)':<10} {'Rerouted'}")
    for r in intensity_rows:
        print(f"{r['scenario']:<16} {r['rainfall_intensity']:<5g} {r['affected_road_count']:<4} {r['closed_road_count']:<4} {r['accessible_households']:<4} {r['accessible_facilities']:<4} {str(r['route_distance_m']):<10} {r['rerouted']}")

    # Demo C: Canal Bridge Closure
    bridge_res = sim.simulate(
        origin_node_id="N-001",
        destination_node_id="N-030",
        vehicle="ambulance",
        scenario="bridge_closure",
        rainfall_intensity=0,
    )
    print("\n=== Demo C: Canal Bridge Closure (N-001 -> N-030, ambulance) ===")
    print(f"  Newly isolated HH: {bridge_res['impact']['newly_isolated_households']}")
    print(f"  Newly inaccessible Fac: {bridge_res['impact']['newly_inaccessible_facilities']}")
    print(f"  Handover status: {bridge_res['handover']['status'] if bridge_res['handover'] else None}")

    # Demo D: Multi-Vehicle Comparison (N-001 -> N-011, heavy_rain 75)
    veh_rows = sim.compare_vehicle_accessibility(
        origin_node_id="N-001",
        destination_node_id="N-011",
        scenario="heavy_rain",
        rainfall_intensity=75,
    )
    print("\n=== Demo D: Four-Vehicle Accessibility (N-001 -> N-011, heavy_rain 75) ===")
    for v in veh_rows:
        print(f"  {v['vehicle']:<12}: base_dist={v['baseline_distance_m']} m -> sim_dist={v['simulated_distance_m']} m | HH {v['baseline_households']}->{v['simulated_households']} | Fac {v['baseline_facilities']}->{v['simulated_facilities']}")

    bench = run_benchmark()
    print("\n=== Phase 6 Benchmark ===")
    print(json.dumps(bench, indent=2))

    if args.export:
        SIMULATIONS_EXPORT_DIR.mkdir(parents=True, exist_ok=True)
        normal_res = sim.simulate(origin_node_id="N-001", destination_node_id="N-022", vehicle="ambulance", scenario="normal", rainfall_intensity=0)
        heavy_res = sim.simulate(origin_node_id="N-001", destination_node_id="N-022", vehicle="ambulance", scenario="heavy_rain", rainfall_intensity=75)
        extreme_res = sim.simulate(origin_node_id="N-001", destination_node_id="N-022", vehicle="ambulance", scenario="extreme_rain", rainfall_intensity=100)
        loc_wl_res = sim.simulate(origin_node_id="N-001", destination_node_id="N-022", vehicle="two_wheeler", scenario="localized_waterlogging", rainfall_intensity=50, assessments=normal_r27)

        _write_json(SIMULATIONS_EXPORT_DIR / "normal.json", normal_res)
        _write_json(SIMULATIONS_EXPORT_DIR / "heavy_rain.json", heavy_res)
        _write_json(SIMULATIONS_EXPORT_DIR / "extreme_rain.json", extreme_res)
        _write_json(SIMULATIONS_EXPORT_DIR / "bridge_closure.json", bridge_res)
        _write_json(SIMULATIONS_EXPORT_DIR / "localized_waterlogging.json", loc_wl_res)
        _write_json(
            SIMULATIONS_EXPORT_DIR / "vehicle_comparison.json",
            [
                {k: v for k, v in row.items() if k != "result"}
                for row in veh_rows
            ],
        )
        _write_json(
            SIMULATIONS_EXPORT_DIR / "rainfall_comparison.json",
            [
                {k: v for k, v in row.items() if k != "result"}
                for row in intensity_rows
            ],
        )
        _write_json(
            SIMULATIONS_EXPORT_DIR / "simulation_summary.json",
            {
                "village_id": "V-001",
                "is_simulation": True,
                "provenance": "simulated",
                "heavy_rain_impact": heavy_res["impact"],
                "heavy_rain_metrics": heavy_res["accessibility_metrics"],
                "bridge_closure_impact": bridge_res["impact"],
                "benchmark": bench,
            },
        )
        print(f"\nExported Phase 6 simulation suite to {SIMULATIONS_EXPORT_DIR}")

    if args.export_preview:
        _write_json(
            SIMULATIONS_EXPORT_DIR / "rainfall_preview_cases.json",
            build_preview_case_bundle("rainfall", intensity_rows),
        )
        _write_json(
            SIMULATIONS_EXPORT_DIR / "vehicle_preview_cases.json",
            build_preview_case_bundle("vehicle", veh_rows),
        )
        print(f"\nExported GIS preview cases to {SIMULATIONS_EXPORT_DIR}")


if __name__ == "__main__":
    main()
