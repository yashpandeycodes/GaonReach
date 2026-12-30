# Phase 7 Infrastructure Engine — Verified Results

## Scope and reproducibility

Phase 7 adds graph-based infrastructure failure and restoration decision
support in the Member 4-owned routing package. The pilot has 34 nodes, 96
directed edges representing 48 physical road segments, 12 synthetic residential
access points, and 8 essential facilities. No frontend, FastAPI, database, or
shared API contract files were changed.

Commands were run from `backend/` on the synthetic `V-001` pilot:

```powershell
python -m pytest tests\routing -q -p no:cacheprovider
python -m app.routing.demo_infrastructure --scenario heavy_rain --top 3 --compare-vehicles
python -m app.routing.demo_infrastructure --restore R-027 --scenario heavy_rain --top 1
python -c "from app.routing.infrastructure import InfrastructureEngine; import json; print(json.dumps(InfrastructureEngine.from_dataset().benchmark(repetitions=3), indent=2))"
python -m app.routing.demo_infrastructure --scenario heavy_rain --top 5 --export
```

## Verification

- Routing regression suite: **77 passed**.
- Pylance diagnostics: no diagnostics in the engine, CLI, or new tests;
  syntax checks passed for the engine and test file.
- Structural analysis reports **6 topological bridge segments** among 48
  physical roads. The graph analysis deduplicates bidirectional arcs and
  preserves parallel edges.
- For the default ambulance / `heavy_rain` analysis, **7 of 12** residential
  access points and **8 of 8** facilities were reachable (75% across the 20
  mapped destinations); baseline and scenario totals are equal in this
  fixture. This is a network-access percentage, not population coverage.
- Heavy-rain ambulance ranking identified six critical roads overall. The
  top displayed roads were `R-001` (77.28), `R-004` (73.35), and `R-003`
  (70.66). Direct impact review can classify a road critical below the numeric
  critical threshold.
- Vehicle comparison displayed `R-001`, `R-004`, `R-003` in the top three for
  ambulance, car, and fire truck; two-wheeler displayed `R-001`, `R-007`.
  The full critical-ID lists were ambulance/car
  `R-001,R-004,R-003,R-007,R-013,R-016`, two-wheeler
  `R-001,R-007,R-016,R-035,R-046`, and fire truck
  `R-001,R-004,R-003,R-007,R-013`. These reflect configured synthetic vehicle
  limits and should not be read as safety certification.
- Simulated restoration of `R-027` in `heavy_rain` completed, but reconnected
  no mapped destination and changed accessibility by **0.0 percentage
  points**. Other restrictions and existing network eligibility remain in
  effect; a restoration candidate is not guaranteed to provide benefit.
- Invalid restoration under `normal` returns a readable CLI argument error,
  without a traceback.
- Generated ten JSON/GeoJSON files. All ten parsed, all six GeoJSON files
  passed FeatureCollection/geometry/property shape checks, the vulnerability
  overlay contains 48 road features, and the structural bridge layer contains
  6 features. Files are in
  `datasets/gis/processed/infrastructure/`.
- Failure, junction-impact, priority, and export features are explicitly
  marked simulated even under the `normal` scenario; the summary's
  `is_simulation` flag separately describes only the scenario overlay.

## Pilot runtime measurements

`InfrastructureEngine.benchmark(repetitions=3)` measured these means and
medians on the current Windows/Python runtime:

| Operation | Mean (ms) | Median (ms) |
|---|---:|---:|
| Physical topology and bridge detection | 0.869 | 0.876 |
| Articulation analysis | 2.381 | 2.192 |
| Edge betweenness | 7.312 | 7.340 |
| Single road failure | 4.492 | 3.666 |
| Complete 48-road ranking | 36.755 | 36.209 |
| Bounded restoration pair analysis | 22.430 | 22.968 |

These are three-run measurements on a small synthetic graph, not production
latency guarantees. Pair analysis is hard-bounded to 12 candidate roads and 66
combinations; results disclose whether the evaluated search was complete.

## Limitations and follow-up

- Synthetic road geometry, facilities, residential access points, scenario
  closures, and vehicle profiles are illustrative only.
- Edge betweenness is a structural dependency measure, not observed traffic.
- Restoration is a non-mutating what-if and does not remove a confirmed
  baseline closure.
- FastAPI wiring and frontend map layers remain Member 2 and Member 1 work,
  respectively; this phase supplies the engine, typed models, exports, and
  integration guides.
- See [INFRASTRUCTURE_ENGINE_GUIDE.md](./INFRASTRUCTURE_ENGINE_GUIDE.md),
  [INFRASTRUCTURE_API_GUIDE.md](./INFRASTRUCTURE_API_GUIDE.md), and
  [INFRASTRUCTURE_UI_GUIDE.md](./INFRASTRUCTURE_UI_GUIDE.md).
