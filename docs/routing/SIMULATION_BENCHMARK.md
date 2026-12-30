# GaonReach — Phase 6 Simulation Benchmark

Measured via `python -m backend.app.routing.demo_monsoon` on **Anandapur Demo Village (`V-001`, 34 nodes, 48 physical segments)** after warm-up runs.

| Operation | Iterations | Mean (ms) | Median (ms) |
|---|---:|---:|---:|
| Scenario config loading (`heavy_rain`) | 20 | 1.281 | 1.171 |
| Vulnerability evaluation (48 segments) | 20 | 0.269 | 0.236 |
| Complete simulation request (`N-001 → N-022`, `ambulance`, `heavy_rain`, incl. alts + impact) | 20 | 36.711 | 34.885 |
| Four-vehicle accessibility comparison | 5 | 152.195 | 156.918 |
| Five-intensity comparison (`0, 25, 50, 75, 100`) | 5 | 193.137 | 174.953 |

*(Python `3.13.7`, NetworkX `3.7`. Synthetic pilot network timings only; not production-scale claims.)*
