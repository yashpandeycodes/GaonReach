# GaonReach — Phase 4 Vehicle-Aware Routing Results

All results below were computed by `python -m backend.app.routing.demo_vehicle_routing --export` on the synthetic **Anandapur Demo Village (`V-001`)** using `DEMO_REFERENCE_TIME = 2026-12-30T10:00:00+05:30` and `MockSuitabilityProvider` (`is_mock: true`).

## 1. Demonstration A — Four-Vehicle Comparison (`N-001 → N-011`)

| Vehicle | Status | Distance (m) | Routing Cost | Min Width (m) | Uses `R-011`? | Reason / Explanation |
|---|---|---:|---:|---:|---|---|
| `two_wheeler` | `route_found` | 969.42 | 1003.93 | 2.2 | Yes | 2.2 m lane satisfies 1.2 m clearance |
| `car` | `route_found` | 1269.20 | 1317.01 | 4.0 | No | `R-011` (2.2 m) < 2.3 m clearance (+299.78 m / +30.92%) |
| `ambulance` | `route_found` | 1269.20 | 1317.01 | 4.0 | No | `R-011` (2.2 m) < 2.5 m clearance (+299.78 m / +30.92%) |
| `fire_truck` | `route_found` | 1269.20 | 1317.01 | 4.0 | No | `R-011` (2.2 m) < 3.5 m clearance & `mixed` surface (+299.78 m) |

## 2. Demonstration B — Condition Penalty vs. Closure (`N-001 → N-022`, `two_wheeler`, `R-027`)

| Case | Status | Distance (m) | Routing Cost | Traversed Segments |
|---|---|---:|---:|---|
| Baseline shortest (`shortest_distance`) | `route_found` | 976.63 | 976.63 | `R-001, R-023, R-024, R-028, R-027` |
| Normal `vehicle_aware` (`R-027` normal) | `route_found` | 976.63 | 1080.47 | `R-001, R-023, R-024, R-028, R-027` |
| High caution (`R-027` waterlogging penalty) | `route_found` | 1045.26 | 1093.07 | `R-001, R-002, R-003, R-004, R-029` |
| Explicitly closed (`R-027` excluded) | `route_found` | 1045.26 | 1093.07 | `R-001, R-002, R-003, R-004, R-029` |

## 3. Demonstration C — Vehicle-Specific Disconnection (`N-001 → N-027`, `R-035`)
- `two_wheeler`: `route_found` — **1,019.92 m** (cost `1267.84`, traverses `R-035` with caution/uncertainty flags).
- `ambulance`: `no_supported_route` (`no_route_reason: "vehicle_unsuitable"`) — blocked by `R-035` (`1.9 m` < `2.5 m` clearance, `dirt` surface unsupported). Foundation for Phase 5 handover point detection at `N-026`.

## 4. Demonstration D — Evidence-Aware Policies (`N-001 → N-014`, `R-016` stale/unknown)
- `shortest_distance`: `route_found` (**1,382.17 m**).
- `vehicle_aware`: `route_found` (**1,382.17 m**) with explicit `uncertainty_flags` (`stale_evidence:R-016`, `unknown_condition:R-016`, `unknown_suitability:R-016`, missing assessments).
- `evidence_strict`: `no_supported_route` (`no_route_reason: "insufficient_evidence"`).

## 5. Benchmark (34 nodes, 48 segments, 50 iterations after 5 warm-ups)
- Suitability adapter: mean `0.252 ms` (median `0.179 ms`)
- Constraint evaluation (48 segments): mean `0.374 ms` (median `0.296 ms`)
- Vehicle Dijkstra (complete request): mean `5.583 ms` (median `4.536 ms`)
- Vehicle A* (complete request): mean `5.738 ms` (median `4.232 ms`)
- Four-vehicle comparison: mean `22.147 ms` (median `18.697 ms`)

*(Scope note: timings reflect the 34-node synthetic pilot village only and are not national-scale benchmarks.)*
