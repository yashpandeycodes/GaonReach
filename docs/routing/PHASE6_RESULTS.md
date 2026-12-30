# GaonReach — Phase 6 Monsoon Simulator Results

All results below were computed dynamically by `python -m backend.app.routing.demo_monsoon --export` on **Anandapur Demo Village (`V-001`)**.

## 1. Demo A — Monsoon Detour (`N-001 → N-022`, `two_wheeler`, normal baseline `R-027`/`R-028`)
- **Normal baseline:** `976.63 m` (`R-001, R-023, R-024, R-028, R-027`)
- **Heavy rain (`75`):** `1,045.26 m` (`R-001, R-002, R-003, R-004, R-029`, `rerouted: True`, `+68.63 m`)
- **Explicit `R-027` closure:** `1,045.26 m` (`R-001, R-002, R-003, R-004, R-029`, `+68.63 m`)

## 2. Demo B — Rainfall Intensity Comparison (`N-001 → N-022`, `two_wheeler`)

| Scenario | Intensity Index | Affected Roads | Closed Roads | Accessible HH (/12) | Accessible Fac (/8) | Route Dist (m) | Rerouted |
|---|---:|---:|---:|---:|---:|---:|---|
| `normal` | 0 | 0 | 0 | 12 | 8 | 976.63 | False |
| `light_rain` | 25 | 4 | 0 | 12 | 8 | 1045.26 | True |
| `moderate_rain` | 50 | 13 | 0 | 12 | 8 | 1045.26 | True |
| `heavy_rain` | 75 | 16 | 3 | 12 | 8 | 1045.26 | True |
| `extreme_rain` | 100 | 29 | 6 | 11 | 8 | 1045.26 | True |

## 3. Demo C — Canal Bridge Closure (`N-001 → N-030`, `ambulance`)
- **Newly isolated households:** `['H-009', 'H-011']` (plus `H-010` already unreachable by ambulance due to `R-044` obstruction)
- **Newly inaccessible facilities:** `['F-007']` (Emergency Assembly Point)
- **Simulated route status:** `no_supported_route` (`handover: no_eligible_handover`)

## 4. Demo D — Four-Vehicle Accessibility (`N-001 → N-011`, `heavy_rain` intensity `75`)
- `two_wheeler`: `969.42 m → 969.42 m`, HH `12 → 12`, Fac `8 → 8`
- `car`: `1,269.20 m → 1,269.20 m`, HH `8 → 8`, Fac `8 → 8`
- `ambulance`: `1,269.20 m → 1,269.20 m`, HH `7 → 7`, Fac `8 → 8`
- `fire_truck`: `1,269.20 m → 1,269.20 m`, HH `4 → 4`, Fac `8 → 8`

## 5. Automated Tests & Exports
- `pytest backend/tests/routing -v -p no:cacheprovider`: **67 passed in 4.32s**.
- Exported 8 JSON bundles in `datasets/gis/processed/simulations/`.
