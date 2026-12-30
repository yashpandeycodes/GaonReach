# GaonReach — Phase 3 Routing Benchmark

All measurements below were collected via `python -m backend.app.routing.demo_routing` using `time.perf_counter()` with 10 warm-up iterations and 100 timed iterations.

> **Scope Disclaimer:** These timings reflect a **34-node, 48-segment synthetic pilot village** on a single local development machine. They must **not** be generalized to district- or national-scale networks without dedicated benchmarking.

## Environment
- **Python:** `3.13.7`
- **NetworkX:** `3.7`
- **Nodes:** `34`
- **Physical Road Segments:** `48` (`96` directed edges)
- **Timed Samples:** `100` (after `10` warm-up runs)

## Measured Timings

| Operation | Mean (ms) | Median (ms) | Min (ms) | Max (ms) |
|---|---:|---:|---:|---:|
| Graph construction (`from_dataset`, cold) | 6.857 | — | — | — |
| Dijkstra shortest route (`N-001 → N-011`, incl. geometry + metrics) | 0.256 | 0.250 | 0.238 | 0.387 |
| A* shortest route (`N-001 → N-011`, incl. geometry + metrics) | 0.219 | 0.211 | 0.203 | 0.346 |
| Spatial snap (PyProj local AEQD + Shapely LineString projection) | 4.144 | 4.047 | 3.828 | 6.283 |

*(Note: A* and Dijkstra are both sub-millisecond on this 34-node network; graph loading is separated from per-query routing time. Re-run `python -m backend.app.routing.demo_routing` to reproduce.)*
