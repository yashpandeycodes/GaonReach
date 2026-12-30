"""CLI demonstration and benchmark runner for Phase 4 vehicle-aware routing.

Run from repository root:
    python -m backend.app.routing.demo_vehicle_routing
    python -m backend.app.routing.demo_vehicle_routing --export
"""

from __future__ import annotations

import argparse
import json
import platform
import statistics
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import networkx as nx

from .constraint_engine import evaluate_segment_constraint
from .route_serialization import to_frontend_route_overlay
from .routing_engine import RoutingEngine
from .routing_policy import RoutingPolicy
from .suitability_adapter import MockSuitabilityProvider, normalize_suitability_assessments
from .vehicle_profiles import load_vehicle_profiles

DEFAULT_EXPORT_PATH = (
    Path(__file__).resolve().parents[3]
    / "datasets"
    / "gis"
    / "processed"
    / "demo_vehicle_routes.json"
)

DEMO_REFERENCE_TIME = datetime.fromisoformat("2026-12-30T10:00:00+05:30")


def run_all_demonstrations() -> dict[str, Any]:
    """Execute Required Demonstrations A, B, C, and D on Anandapur Demo Village."""
    engine = RoutingEngine.from_dataset()
    mock_provider = MockSuitabilityProvider.from_file()
    mock_assessments = mock_provider.get_assessments()

    # Demo A1: Width-only isolation (no condition penalties) from N-001 -> N-011
    demo_a_width_only = engine.compare_vehicles(
        "N-001",
        "N-011",
        assessments=[],
        policy=RoutingPolicy.VEHICLE_AWARE,
    )

    # Demo A2: Full vehicle-aware policy with mock suitability assessments
    demo_a_full = engine.compare_vehicles(
        "N-001",
        "N-011",
        assessments=mock_assessments,
        policy=RoutingPolicy.VEHICLE_AWARE,
        reference_time=DEMO_REFERENCE_TIME,
    )

    # Demo B: Condition-aware route selection (N-001 -> N-022 around R-027 using two_wheeler,
    # which supports dirt R-028 so R-027 remains eligible unless penalized/closed)
    demo_b_baseline = engine.shortest_route("N-001", "N-022")
    demo_b_normal_veh = engine.vehicle_route(
        "N-001",
        "N-022",
        vehicle="two_wheeler",
        assessments=[
            {
                "segment_id": "R-027",
                "vehicle": "two_wheeler",
                "status": "suitable",
                "condition": "normal",
                "evidence_status": "simulated_verified",
                "freshness_status": "fresh",
            },
            {
                "segment_id": "R-028",
                "vehicle": "two_wheeler",
                "status": "suitable",
                "condition": "normal",
                "evidence_status": "simulated_verified",
                "freshness_status": "fresh",
            },
        ],
    )
    demo_b_caution = engine.vehicle_route(
        "N-001",
        "N-022",
        vehicle="two_wheeler",
        assessments=[
            {
                "segment_id": "R-027",
                "vehicle": "two_wheeler",
                "status": "caution",
                "condition": "waterlogging",
                "evidence_status": "unverified",
                "freshness_status": "fresh",
            },
            {
                "segment_id": "R-028",
                "vehicle": "two_wheeler",
                "status": "suitable",
                "condition": "normal",
                "evidence_status": "simulated_verified",
                "freshness_status": "fresh",
            },
        ],
    )
    demo_b_closed = engine.vehicle_route(
        "N-001",
        "N-022",
        vehicle="two_wheeler",
        excluded_segment_ids=["R-027"],
    )

    # Demo C: Vehicle-specific disconnection (N-001 -> N-027 via narrow R-035)
    demo_c_two_wheeler = engine.vehicle_route(
        "N-001",
        "N-027",
        vehicle="two_wheeler",
        assessments=mock_assessments,
        reference_time=DEMO_REFERENCE_TIME,
    )
    demo_c_ambulance = engine.vehicle_route(
        "N-001",
        "N-027",
        vehicle="ambulance",
        assessments=mock_assessments,
        reference_time=DEMO_REFERENCE_TIME,
    )

    # Demo D: Evidence-aware policies (N-001 -> N-014 using R-016 with stale/unknown evidence)
    demo_d_policies = {}
    for pol in (
        RoutingPolicy.SHORTEST_DISTANCE,
        RoutingPolicy.VEHICLE_AWARE,
        RoutingPolicy.EVIDENCE_STRICT,
    ):
        demo_d_policies[pol.value] = engine.vehicle_route(
            "N-001",
            "N-014",
            vehicle="ambulance",
            policy=pol,
            assessments=mock_assessments,
            reference_time=DEMO_REFERENCE_TIME,
        )

    return {
        "demo_a_width_only": demo_a_width_only,
        "demo_a_full": demo_a_full,
        "demo_b": {
            "baseline_shortest": demo_b_baseline,
            "normal_vehicle_aware": demo_b_normal_veh,
            "high_caution_waterlogging": demo_b_caution,
            "explicitly_closed": demo_b_closed,
        },
        "demo_c": {
            "two_wheeler": demo_c_two_wheeler,
            "ambulance": demo_c_ambulance,
        },
        "demo_d_evidence_policies": demo_d_policies,
    }


def run_benchmark(iterations: int = 50) -> dict[str, Any]:
    """Measure Phase 4 adapter, constraint, Dijkstra, A*, and 4-vehicle comparison timings."""
    engine = RoutingEngine.from_dataset()
    mock_assessments = MockSuitabilityProvider.from_file().get_assessments()
    profiles = load_vehicle_profiles()
    amb_profile = profiles[engine.vehicle_route("N-001", "N-011", vehicle="ambulance")["vehicle"] if False else list(profiles.keys())[2]]
    segments = engine.road_graph.get_physical_segments()

    # Warm-up
    for _ in range(5):
        normalize_suitability_assessments(mock_assessments, vehicle=amb_profile.vehicle_category, reference_time=DEMO_REFERENCE_TIME)
        engine.vehicle_route("N-001", "N-011", vehicle="ambulance", assessments=mock_assessments, algorithm="dijkstra")
        engine.vehicle_route("N-001", "N-011", vehicle="ambulance", assessments=mock_assessments, algorithm="astar")
        engine.compare_vehicles("N-001", "N-011", assessments=mock_assessments)

    t_adapter: list[float] = []
    t_constraints: list[float] = []
    t_dijk: list[float] = []
    t_astar: list[float] = []
    t_compare4: list[float] = []

    for _ in range(iterations):
        t0 = time.perf_counter()
        norm = normalize_suitability_assessments(mock_assessments, vehicle=amb_profile.vehicle_category, reference_time=DEMO_REFERENCE_TIME)
        t_adapter.append((time.perf_counter() - t0) * 1000.0)

        t0 = time.perf_counter()
        for seg in segments:
            evaluate_segment_constraint(seg, profile=amb_profile, policy=RoutingPolicy.VEHICLE_AWARE, assessment=norm.get(seg["segment_id"]))
        t_constraints.append((time.perf_counter() - t0) * 1000.0)

        t0 = time.perf_counter()
        engine.vehicle_route("N-001", "N-011", vehicle="ambulance", assessments=mock_assessments, algorithm="dijkstra", reference_time=DEMO_REFERENCE_TIME)
        t_dijk.append((time.perf_counter() - t0) * 1000.0)

        t0 = time.perf_counter()
        engine.vehicle_route("N-001", "N-011", vehicle="ambulance", assessments=mock_assessments, algorithm="astar", reference_time=DEMO_REFERENCE_TIME)
        t_astar.append((time.perf_counter() - t0) * 1000.0)

        t0 = time.perf_counter()
        engine.compare_vehicles("N-001", "N-011", assessments=mock_assessments, reference_time=DEMO_REFERENCE_TIME)
        t_compare4.append((time.perf_counter() - t0) * 1000.0)

    def _stats(vals: list[float]) -> dict[str, float]:
        return {
            "mean_ms": round(statistics.mean(vals), 3),
            "median_ms": round(statistics.median(vals), 3),
        }

    return {
        "python_version": platform.python_version(),
        "networkx_version": nx.__version__,
        "node_count": engine.road_graph.node_count,
        "physical_road_count": engine.road_graph.physical_segment_count,
        "iterations": iterations,
        "suitability_adapter": _stats(t_adapter),
        "constraint_evaluation_48_segments": _stats(t_constraints),
        "vehicle_dijkstra_total": _stats(t_dijk),
        "vehicle_astar_total": _stats(t_astar),
        "four_vehicle_comparison": _stats(t_compare4),
    }


def _print_comparison_table(title: str, rows: list[dict[str, Any]]) -> None:
    print(f"\n=== {title} ===")
    print(f"{'Vehicle':<13} {'Status':<20} {'Dist (m)':<10} {'Cost':<10} {'MinW (m)':<9} {'Excl':<5} Explanation")
    print("-" * 110)
    for r in rows:
        dist = f"{r['total_distance_m']:.2f}" if r["total_distance_m"] is not None else "-"
        cost = f"{r['routing_cost']:.2f}" if r["routing_cost"] is not None else "-"
        minw = f"{r['min_known_width_m']:.1f}" if r["min_known_width_m"] is not None else "-"
        excl = len(r.get("excluded_segments", []))
        print(f"{r['vehicle']:<13} {r['status']:<20} {dist:<10} {cost:<10} {minw:<9} {excl:<5} {r['explanation']}")


def main() -> None:
    parser = argparse.ArgumentParser(description="GaonReach Phase 4 Vehicle-Aware Routing Demo")
    parser.add_argument("--export", action="store_true", help="Export demo results JSON to datasets/gis/processed/demo_vehicle_routes.json")
    args = parser.parse_args()

    demos = run_all_demonstrations()
    _print_comparison_table("Demo A1: Width-Only Isolation (N-001 -> N-011)", demos["demo_a_width_only"])
    _print_comparison_table("Demo A2: Full Vehicle-Aware + Mock Suitability (N-001 -> N-011)", demos["demo_a_full"])

    print("\n=== Demo B: Condition-Aware Route Selection (N-001 -> N-022, R-027) ===")
    for label, key in (
        ("Baseline shortest", "baseline_shortest"),
        ("Normal vehicle-aware", "normal_vehicle_aware"),
        ("High caution waterlogging", "high_caution_waterlogging"),
        ("Explicitly closed", "explicitly_closed"),
    ):
        r = demos["demo_b"][key]
        print(f"  {label:<26}: {r['status']} | dist={r['total_distance_m']} m | cost={r['routing_cost']} | segs={r['segment_ids']}")

    print("\n=== Demo C: Vehicle-Specific Disconnection (N-001 -> N-027, R-035) ===")
    for veh in ("two_wheeler", "ambulance"):
        r = demos["demo_c"][veh]
        print(f"  {veh:<13}: {r['status']} | dist={r['total_distance_m']} | reason={r.get('no_route_reason')} | {r['explanation']}")

    print("\n=== Demo D: Evidence-Aware Policies (N-001 -> N-014, R-016 stale/unknown) ===")
    for pol, r in demos["demo_d_evidence_policies"].items():
        print(f"  {pol:<18}: {r['status']} | dist={r['total_distance_m']} | reason={r.get('no_route_reason')} | flags={r.get('uncertainty_flags')}")

    bench = run_benchmark()
    print("\n=== Benchmark (34 nodes, 48 segments) ===")
    print(json.dumps(bench, indent=2))

    if args.export:
        frontend_overlays = [
            overlay
            for overlay in (
                to_frontend_route_overlay(demos["demo_b"]["baseline_shortest"], route_id="demo_b_ref"),
                to_frontend_route_overlay(demos["demo_b"]["high_caution_waterlogging"], route_id="demo_b_caution"),
                to_frontend_route_overlay(demos["demo_c"]["two_wheeler"], route_id="demo_c_two_wheeler"),
            )
            if overlay is not None
        ]
        export_payload = {
            "village_id": "V-001",
            "is_synthetic": True,
            "is_mock_suitability": True,
            "reference_timestamp": DEMO_REFERENCE_TIME.isoformat(),
            "demonstrations": demos,
            "frontend_overlays": frontend_overlays,
            "benchmark": bench,
        }
        DEFAULT_EXPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
        DEFAULT_EXPORT_PATH.write_text(
            json.dumps(export_payload, indent=2, default=str),
            encoding="utf-8",
        )
        print(f"\nExported Phase 4 demo JSON to {DEFAULT_EXPORT_PATH}")


if __name__ == "__main__":
    main()
