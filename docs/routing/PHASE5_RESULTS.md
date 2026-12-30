# GaonReach — Phase 5 Advanced Routing Results

All results below were computed by `python -m backend.app.routing.demo_advanced_routing --export` on **Anandapur Demo Village (`V-001`)** (`DEMO_REFERENCE_TIME = 2026-12-30T10:00:00+05:30`).

## 1. Demo A — Four-Vehicle Alternative Comparison (`N-001 → N-011`)

| Vehicle | Primary (m) | Alt 1 (m / Overlap) | Alt 2 (m / Overlap) | Alt 3 (m / Overlap) |
|---|---:|---|---|---|
| `two_wheeler` | 969.42 | 981.43 m (`+12.01 m`, `59.1%`) | 1269.20 m (`+299.78 m`, `41.3%`) | 1415.35 m (`+445.93 m`, `79.8%`) |
| `car` | 1269.20 | 1604.69 m (`+335.49 m`, `77.8%`) | 1990.92 m (`+721.72 m`, `69.5%`) | 2009.79 m (`+740.59 m`, `54.4%`) |
| `ambulance` | 1269.20 | 1604.69 m (`+335.49 m`, `77.8%`) | 1990.92 m (`+721.72 m`, `69.5%`) | 2009.79 m (`+740.59 m`, `54.4%`) |
| `fire_truck` | 1269.20 | 1604.69 m (`+335.49 m`, `77.8%`) | 2551.15 m (`+1281.95 m`, `62.3%`) | *Only 2 valid alternatives* |

## 2. Demo B — Blocked Primary Road (`N-001 → N-022`, `two_wheeler`, `R-027`)
- Baseline primary: **976.63 m** (`R-001, R-023, R-024, R-028, R-027`) + 3 alternatives.
- Excluding `R-027`: **1,045.26 m** (`R-001, R-002, R-003, R-004, R-029`) + 3 alternatives (`R-027` absent from all).

## 3. Demo C — Emergency Handover (`N-001 → N-027`, `R-035`)
- `two_wheeler`: `ALTERNATIVE_ROUTE_AVAILABLE` (**1,019.92 m**).
- `ambulance`: `VEHICLE_RESTRICTED` → `handover_candidate_available` (`HP-001` at `N-026`, `simulated_verified`), vehicle route **844.98 m**, remaining mapped distance **174.94 m** (`remaining_access_verified: false`, `requires_human_confirmation: true`).

## 4. Demo D — Bridge Disconnection (`N-001 → N-030`, excluding `R-007`)
- Closed `R-007`: `DESTINATION_DISCONNECTED`, `handover: no_eligible_handover`, `unreachable_facilities: ['F-007']`, `unreachable_residential: 8`, `boundary: ['R-007']` (exact unique bottleneck).
- Restored: `ALTERNATIVE_ROUTE_AVAILABLE` (**1,554.63 m**).

## 5. Demo E — Insufficient Evidence (`N-001 → N-014`, `evidence_strict`)
- Status: `INSUFFICIENT_EVIDENCE`, `handover: no_eligible_handover`, `unverified_candidates_requiring_confirmation: 1` (`HP-003`).

## 6. Benchmark (34 nodes, 48 segments, `ambulance`, `max_alternatives=3`, `max_candidates=30`, 30 runs)
- Primary route: mean `11.383 ms` (median `10.163 ms`)
- Alternative generation (`8` candidates inspected): mean `58.720 ms` (median `53.001 ms`)
- Diversity evaluation: mean `0.032 ms` (median `0.027 ms`)
- Reachability analysis: mean `11.944 ms` (median `11.268 ms`)
- Boundary detection: mean `8.620 ms` (median `7.931 ms`)
- Handover evaluation: mean `72.270 ms` (median `63.001 ms`)
- Complete accessibility analysis: mean `78.051 ms` (median `68.074 ms`)
