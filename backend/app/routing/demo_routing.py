"""Demo runner & compact precomputed route index exporter for MapPreview.

Run from repository root:
    python -m backend.app.routing.demo_routing
"""

from __future__ import annotations

import json
import platform
import statistics
import time
from pathlib import Path
from typing import Any

import networkx as nx

from .routing_engine import RoutingEngine

DEFAULT_OUTPUT_PATH = (
    Path(__file__).resolve().parents[3]
    / "datasets"
    / "gis"
    / "processed"
    / "precomputed_routes.json"
)


def export_precomputed_routes(
    output_path: Path | None = None,
    data_dir: Path | str | None = None,
) -> dict[str, Any]:
    """Export compact all-pairs shortest-path index (without duplicating geometry)."""
    engine = RoutingEngine.from_dataset(data_dir)
    node_ids = sorted(engine.road_graph.graph.nodes)
    pairs: dict[str, dict[str, Any]] = {}

    for u in node_ids:
        for v in node_ids:
            if u == v:
                continue
            res = engine.shortest_route(u, v, algorithm="dijkstra")
            if res["status"] != "route_found":
                continue
            pairs[f"{u}__{v}"] = {
                "o": u,
                "d": v,
                "s": res["segment_ids"],
                "r": [1 if e["is_reverse"] else 0 for e in res["directed_edges"]],
                "m": res["total_distance_m"],
            }

    payload = {
        "village_id": engine.road_graph.village_id,
        "provenance": "precomputed_python_dijkstra",
        "is_vehicle_aware": False,
        "node_count": len(node_ids),
        "pair_count": len(pairs),
        "algorithm": "dijkstra",
        "note": (
            "Compact precomputed distance-only shortest-path index generated from "
            "the Phase 1 synthetic network. Route geometry is reconstructed from "
            "roads.geojson without duplicating coordinates."
        ),
        "pairs": pairs,
    }

    target = Path(output_path) if output_path is not None else DEFAULT_OUTPUT_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
    return payload


def run_benchmark(iterations: int = 100) -> dict[str, Any]:
    """Measure graph construction, Dijkstra, A*, geometry, and snapping timings."""
    t0 = time.perf_counter()
    engine = RoutingEngine.from_dataset()
    build_ms = (time.perf_counter() - t0) * 1000.0

    # Warm-up
    for _ in range(10):
        engine.shortest_route("N-001", "N-011", algorithm="dijkstra")
        engine.shortest_route("N-001", "N-011", algorithm="astar")
        engine.snap_location((85.8241, 20.2935))

    dijk_times: list[float] = []
    astar_times: list[float] = []
    snap_times: list[float] = []

    for _ in range(iterations):
        t = time.perf_counter()
        engine.shortest_route("N-001", "N-011", algorithm="dijkstra")
        dijk_times.append((time.perf_counter() - t) * 1000.0)

        t = time.perf_counter()
        engine.shortest_route("N-001", "N-011", algorithm="astar")
        astar_times.append((time.perf_counter() - t) * 1000.0)

        t = time.perf_counter()
        engine.snap_location((85.8241, 20.2935))
        snap_times.append((time.perf_counter() - t) * 1000.0)

    def _stats(samples: list[float]) -> dict[str, float]:
        return {
            "mean_ms": round(statistics.mean(samples), 3),
            "median_ms": round(statistics.median(samples), 3),
            "min_ms": round(min(samples), 3),
            "max_ms": round(max(samples), 3),
        }

    return {
        "python_version": platform.python_version(),
        "networkx_version": nx.__version__,
        "node_count": engine.road_graph.node_count,
        "physical_road_count": engine.road_graph.physical_segment_count,
        "iterations": iterations,
        "graph_build_ms": round(build_ms, 3),
        "dijkstra_with_geometry_and_metrics": _stats(dijk_times),
        "astar_with_geometry_and_metrics": _stats(astar_times),
        "spatial_snap": _stats(snap_times),
    }


def main() -> None:
    payload = export_precomputed_routes()
    size_kb = DEFAULT_OUTPUT_PATH.stat().st_size / 1024.0
    print(
        f"Exported {payload['pair_count']} precomputed routes "
        f"to {DEFAULT_OUTPUT_PATH} ({size_kb:.1f} KB)"
    )

    engine = RoutingEngine.from_dataset()
    demo_a_dijk = engine.shortest_route("N-001", "N-011", algorithm="dijkstra")
    demo_a_astar = engine.shortest_route("N-001", "N-011", algorithm="astar")
    demo_b_excl = engine.shortest_route("N-001", "N-011", excluded_segment_ids=["R-011"])
    demo_c_base = engine.shortest_route("N-001", "N-022")
    demo_c_detour = engine.shortest_route("N-001", "N-022", excluded_segment_ids=["R-027"])
    demo_d_disc = engine.shortest_route("N-001", "N-030", excluded_segment_ids=["R-007"])
    demo_e_rev = engine.shortest_route("N-011", "N-001")
    snap = engine.snap_location((85.8240, 20.2934))

    print("DEMO_A_DIJK:", demo_a_dijk["total_distance_m"], demo_a_dijk["segment_ids"])
    print("DEMO_A_ASTAR:", demo_a_astar["total_distance_m"], demo_a_astar["segment_ids"])
    print("DEMO_B_EXCL_R011:", demo_b_excl["total_distance_m"], demo_b_excl["segment_ids"])
    print("DEMO_C_BASE:", demo_c_base["total_distance_m"], demo_c_base["segment_ids"])
    print("DEMO_C_DETOUR:", demo_c_detour["total_distance_m"], demo_c_detour["segment_ids"])
    print("DEMO_D_DISC:", demo_d_disc["status"], demo_d_disc["explanation"])
    print("DEMO_E_REV:", demo_e_rev["total_distance_m"], demo_e_rev["segment_ids"])
    print("SNAP_SAMPLE:", snap)
    print("STATS:", json.dumps(engine.statistics(), indent=2))
    print("BENCHMARK:", json.dumps(run_benchmark(), indent=2))


if __name__ == "__main__":
    main()
