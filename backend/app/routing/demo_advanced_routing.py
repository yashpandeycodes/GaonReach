"""CLI demonstration, export, and benchmark for Phase 5 advanced routing.

Run from repository root:
    python -m backend.app.routing.demo_advanced_routing
    python -m backend.app.routing.demo_advanced_routing --export
    python -m backend.app.routing.demo_advanced_routing --origin N-001 --destination N-011
"""

from __future__ import annotations

import argparse
import json
import platform
import statistics
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import networkx as nx

from .constants import VehicleCategory
from .route_diversity import compute_route_overlap
from .route_serialization import to_frontend_route_overlay
from .routing_engine import RoutingEngine
from .routing_policy import RoutingPolicy
from .suitability_adapter import MockSuitabilityProvider

DEMO_REFERENCE_TIME = datetime.fromisoformat("2026-12-30T10:00:00+05:30")
PHASE5_EXPORT_DIR = (
    Path(__file__).resolve().parents[3]
    / "datasets"
    / "gis"
    / "processed"
    / "phase5"
)


def run_phase5_demonstrations(
    origin_node_id: str = "N-001",
    destination_node_id: str = "N-011",
) -> dict[str, Any]:
    """Execute Demonstrations A–E on Anandapur Demo Village (V-001)."""
    engine = RoutingEngine.from_dataset()
    mock_assessments = MockSuitabilityProvider.from_file().get_assessments()

    # Demo A: Multiple alternative routes across all 4 vehicles
    demo_a: dict[str, Any] = {}
    for veh in VehicleCategory:
        demo_a[veh.value] = engine.alternative_routes(
            origin_node_id,
            destination_node_id,
            vehicle=veh,
            assessments=mock_assessments,
            policy=RoutingPolicy.VEHICLE_AWARE,
            max_alternatives=3,
            reference_time=DEMO_REFERENCE_TIME,
        )

    # Demo B: Blocked primary road (N-001 -> N-022, baseline vs excluding R-027)
    normal_r27_assessments = [
        {"segment_id": "R-027", "vehicle": "two_wheeler", "status": "suitable", "condition": "normal", "evidence_status": "simulated_verified", "freshness_status": "fresh"},
        {"segment_id": "R-028", "vehicle": "two_wheeler", "status": "suitable", "condition": "normal", "evidence_status": "simulated_verified", "freshness_status": "fresh"},
    ]
    demo_b_baseline = engine.alternative_routes(
        "N-001",
        "N-022",
        vehicle="two_wheeler",
        assessments=normal_r27_assessments,
        max_alternatives=3,
        reference_time=DEMO_REFERENCE_TIME,
    )
    demo_b_blocked = engine.alternative_routes(
        "N-001",
        "N-022",
        vehicle="two_wheeler",
        assessments=normal_r27_assessments,
        max_alternatives=3,
        excluded_segment_ids=["R-027"],
        reference_time=DEMO_REFERENCE_TIME,
    )

    # Demo C: Emergency handover (N-001 -> N-027 via restricted R-035)
    demo_c_ambulance = engine.analyse_accessibility(
        "N-001",
        "N-027",
        vehicle="ambulance",
        assessments=mock_assessments,
        policy=RoutingPolicy.VEHICLE_AWARE,
        reference_time=DEMO_REFERENCE_TIME,
    )
    demo_c_two_wheeler = engine.analyse_accessibility(
        "N-001",
        "N-027",
        vehicle="two_wheeler",
        assessments=mock_assessments,
        policy=RoutingPolicy.VEHICLE_AWARE,
        reference_time=DEMO_REFERENCE_TIME,
    )

    # Demo D: Bridge disconnection (excluding R-007 to East Cluster Hub N-030)
    demo_d_bridge_closed = engine.analyse_accessibility(
        "N-001",
        "N-030",
        vehicle="ambulance",
        assessments=mock_assessments,
        excluded_segment_ids=["R-007"],
        reference_time=DEMO_REFERENCE_TIME,
    )
    demo_d_restored = engine.analyse_accessibility(
        "N-001",
        "N-030",
        vehicle="ambulance",
        assessments=mock_assessments,
        reference_time=DEMO_REFERENCE_TIME,
    )

    # Demo E: Insufficient evidence (N-001 -> N-014 via R-016 under evidence_strict,
    # using a controlled fixture where the only nearby handover candidate is unverified)
    unverified_handover_fixture = [
        {
            "candidate_id": "HP-003",
            "node_id": "N-013",
            "name": "Water Tank North-East Junction",
            "category": "open_junction",
            "source": "synthetic",
            "verification_state": "unverified",
            "is_simulated": True,
            "supported_vehicles": ["ambulance"],
        }
    ]
    demo_e_strict = engine.analyse_accessibility(
        "N-001",
        "N-014",
        vehicle="ambulance",
        assessments=mock_assessments,
        policy=RoutingPolicy.EVIDENCE_STRICT,
        handover_candidates=unverified_handover_fixture,
        reference_time=DEMO_REFERENCE_TIME,
    )

    return {
        "demo_a_four_vehicle_alternatives": demo_a,
        "demo_b_blocked_primary": {
            "baseline": demo_b_baseline,
            "excluded_R027": demo_b_blocked,
        },
        "demo_c_emergency_handover": {
            "ambulance": demo_c_ambulance,
            "two_wheeler": demo_c_two_wheeler,
        },
        "demo_d_bridge_disconnection": {
            "bridge_closed_R007": demo_d_bridge_closed,
            "restored": demo_d_restored,
        },
        "demo_e_insufficient_evidence": demo_e_strict,
    }


def run_benchmark(iterations: int = 30) -> dict[str, Any]:
    """Measure Phase 5 alternative, reachability, boundary, handover, and accessibility timings."""
    engine = RoutingEngine.from_dataset()
    mock_assessments = MockSuitabilityProvider.from_file().get_assessments()
    seg_lengths = {
        str(s["segment_id"]): float(s["length_m"])
        for s in engine.road_graph.get_physical_segments()
    }

    # Warm-up
    for _ in range(3):
        engine.alternative_routes("N-001", "N-011", vehicle="ambulance", assessments=mock_assessments, max_alternatives=3, reference_time=DEMO_REFERENCE_TIME)
        engine.reachable_network("N-001", vehicle="ambulance", assessments=mock_assessments, reference_time=DEMO_REFERENCE_TIME)
        engine.find_handover_point("N-001", "N-027", vehicle="ambulance", assessments=mock_assessments, reference_time=DEMO_REFERENCE_TIME)

    t_prim: list[float] = []
    t_alt: list[float] = []
    t_div: list[float] = []
    t_reach: list[float] = []
    t_bound: list[float] = []
    t_handover: list[float] = []
    t_full: list[float] = []

    last_alt_bundle: dict[str, Any] = {}
    for _ in range(iterations):
        t0 = time.perf_counter()
        engine.vehicle_route("N-001", "N-011", vehicle="ambulance", assessments=mock_assessments, reference_time=DEMO_REFERENCE_TIME)
        t_prim.append((time.perf_counter() - t0) * 1000.0)

        t0 = time.perf_counter()
        last_alt_bundle = engine.alternative_routes("N-001", "N-011", vehicle="ambulance", assessments=mock_assessments, max_alternatives=3, reference_time=DEMO_REFERENCE_TIME)
        t_alt.append((time.perf_counter() - t0) * 1000.0)

        if last_alt_bundle["alternatives"]:
            s1 = last_alt_bundle["primary_route"]["segment_ids"]
            s2 = last_alt_bundle["alternatives"][0]["segment_ids"]
            t0 = time.perf_counter()
            compute_route_overlap(s1, s2, seg_lengths)
            t_div.append((time.perf_counter() - t0) * 1000.0)

        t0 = time.perf_counter()
        engine.reachable_network("N-001", vehicle="ambulance", assessments=mock_assessments, reference_time=DEMO_REFERENCE_TIME)
        t_reach.append((time.perf_counter() - t0) * 1000.0)

        t0 = time.perf_counter()
        engine.access_boundary("N-001", "N-027", vehicle="ambulance", assessments=mock_assessments, reference_time=DEMO_REFERENCE_TIME)
        t_bound.append((time.perf_counter() - t0) * 1000.0)

        t0 = time.perf_counter()
        engine.find_handover_point("N-001", "N-027", vehicle="ambulance", assessments=mock_assessments, reference_time=DEMO_REFERENCE_TIME)
        t_handover.append((time.perf_counter() - t0) * 1000.0)

        t0 = time.perf_counter()
        engine.analyse_accessibility("N-001", "N-011", vehicle="ambulance", assessments=mock_assessments, max_alternatives=3, reference_time=DEMO_REFERENCE_TIME)
        t_full.append((time.perf_counter() - t0) * 1000.0)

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
        "vehicle": "ambulance",
        "max_alternatives_requested": 3,
        "candidate_search_limit": 30,
        "candidates_inspected_sample": last_alt_bundle.get("search_metadata", {}).get("candidates_examined", 0),
        "iterations": iterations,
        "primary_route": _stats(t_prim),
        "alternative_generation": _stats(t_alt),
        "diversity_evaluation": _stats(t_div) if t_div else {"mean_ms": 0.0, "median_ms": 0.0},
        "reachability_analysis": _stats(t_reach),
        "boundary_detection": _stats(t_bound),
        "handover_evaluation": _stats(t_handover),
        "complete_accessibility_analysis": _stats(t_full),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="GaonReach Phase 5 Advanced Routing Demo")
    parser.add_argument("--origin", default="N-001")
    parser.add_argument("--destination", default="N-011")
    parser.add_argument("--export", action="store_true", help="Export Phase 5 JSON bundles to datasets/gis/processed/phase5/")
    args = parser.parse_args()

    demos = run_phase5_demonstrations(args.origin, args.destination)

    print(f"\n=== Demo A: Four-Vehicle Alternatives ({args.origin} -> {args.destination}) ===")
    for veh, bundle in demos["demo_a_four_vehicle_alternatives"].items():
        prim = bundle["primary_route"]
        alts = bundle["alternatives"]
        print(f"  {veh:<12} | Primary: {prim['total_distance_m']} m ({prim['segment_ids']}) | Alts: {len(alts)}")
        for a in alts:
            print(f"    -> {a['route_id']} (rank {a['rank']}): {a['total_distance_m']} m (+{a['additional_distance_m']} m), overlap={a['overlap_percent']}%, div={a['diversity_percent']}%, segs={a['segment_ids']}")

    print("\n=== Demo B: Blocked Primary Road (N-001 -> N-022, excluding R-027) ===")
    b_base = demos["demo_b_blocked_primary"]["baseline"]
    b_excl = demos["demo_b_blocked_primary"]["excluded_R027"]
    print(f"  Baseline primary: {b_base['primary_route']['total_distance_m']} m {b_base['primary_route']['segment_ids']} | Alts: {len(b_base['alternatives'])}")
    print(f"  Excl R-027 primary: {b_excl['primary_route']['total_distance_m']} m {b_excl['primary_route']['segment_ids']} | Alts: {len(b_excl['alternatives'])}")

    print("\n=== Demo C: Emergency Handover (N-001 -> N-027) ===")
    c_amb = demos["demo_c_emergency_handover"]["ambulance"]
    c_tw = demos["demo_c_emergency_handover"]["two_wheeler"]
    print(f"  Two-Wheeler: {c_tw['accessibility_status']} | dist={c_tw['primary_route']['total_distance_m']} m")
    print(f"  Ambulance:   {c_amb['accessibility_status']} | handover={c_amb['handover_status']} | rem_dist={c_amb['handover']['remaining_network_distance_m']} m | {c_amb['explanation']}")

    print("\n=== Demo D: Bridge Disconnection (N-001 -> N-030, excluding R-007) ===")
    d_closed = demos["demo_d_bridge_disconnection"]["bridge_closed_R007"]
    d_rest = demos["demo_d_bridge_disconnection"]["restored"]
    print(f"  Closed R-007: {d_closed['accessibility_status']} | handover={d_closed['handover_status']} | unreachable_fac={d_closed['reachability']['unreachable_facility_ids']} | unreachable_res={len(d_closed['reachability']['unreachable_residential_ids'])} | boundary={[b['restricted_segment_id'] for b in d_closed['boundary']['boundary_edges']]}")
    print(f"  Restored:     {d_rest['accessibility_status']} | dist={d_rest['primary_route']['total_distance_m']} m")

    print("\n=== Demo E: Insufficient Evidence (N-001 -> N-014, evidence_strict) ===")
    e_res = demos["demo_e_insufficient_evidence"]
    print(f"  Status: {e_res['accessibility_status']} | handover={e_res['handover_status']} | unverified_candidates={len(e_res['handover'].get('unverified_candidates_requiring_confirmation', []))}")

    bench = run_benchmark()
    print("\n=== Phase 5 Benchmark ===")
    print(json.dumps(bench, indent=2))

    if args.export:
        PHASE5_EXPORT_DIR.mkdir(parents=True, exist_ok=True)
        amb_bundle = demos["demo_a_four_vehicle_alternatives"]["ambulance"]
        overlays = []
        prim_ov = to_frontend_route_overlay(amb_bundle["primary_route"], route_id="amb_primary", role="primary")
        if prim_ov:
            overlays.append(prim_ov)
        for alt in amb_bundle["alternatives"]:
            ov = to_frontend_route_overlay(alt, route_id=alt["route_id"], label=alt["label"], role="alternative")
            if ov:
                overlays.append(ov)

        export_doc = {
            "village_id": "V-001",
            "is_synthetic": True,
            "is_mock_suitability": True,
            "reference_timestamp": DEMO_REFERENCE_TIME.isoformat(),
            "frontend_route_overlays": overlays,
            "handover_demo": c_amb["handover"],
            "bridge_disconnection_demo": d_closed,
            "insufficient_evidence_demo": e_res,
            "benchmark": bench,
        }
        out_path = PHASE5_EXPORT_DIR / "phase5_accessibility_export.json"
        out_path.write_text(json.dumps(export_doc, indent=2, default=str), encoding="utf-8")
        print(f"\nExported Phase 5 JSON to {out_path}")


if __name__ == "__main__":
    main()
