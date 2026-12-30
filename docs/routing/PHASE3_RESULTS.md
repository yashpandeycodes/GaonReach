# GaonReach — Phase 3 Routing Results

Actual outputs computed by `backend/app/routing/demo_routing.py` on **Anandapur Demo Village (`V-001`)**. No results are hardcoded.

## Demonstration Cases

| Case | Origin | Destination | Algorithm | Excluded | Status | Distance (m) | Segments | Traversed Segments |
|---|---|---|---|---|---|---:|---:|---|
| Demo A (PHC shortest) | `N-001` | `N-011` | Dijkstra | None | `route_found` | 969.42 | 5 | `R-001, R-002, R-008, R-009, R-011` |
| Demo A (PHC shortest) | `N-001` | `N-011` | A* | None | `route_found` | 969.42 | 5 | `R-001, R-002, R-008, R-009, R-011` |
| Demo B (exclude `R-011`) | `N-001` | `N-011` | Dijkstra | `R-011` | `route_found` | 1,269.20 | 6 | `R-001, R-002, R-003, R-004, R-012, R-013` |
| Demo C (Monsoon baseline) | `N-001` | `N-022` | Dijkstra | None | `route_found` | 976.63 | 5 | `R-001, R-023, R-024, R-028, R-027` |
| Demo C (Monsoon detour) | `N-001` | `N-022` | Dijkstra | `R-027` | `route_found` | 1,045.26 | 5 | `R-001, R-002, R-003, R-004, R-029` |
| Demo D (Bridge closure) | `N-001` | `N-030` | Dijkstra | `R-007` | `no_route` | — | 0 | Disconnected (`R-007` excluded) |
| Demo E (Reverse geometry) | `N-011` | `N-001` | Dijkstra | None | `route_found` | 969.42 | 5 | `R-011, R-009, R-008, R-002, R-001` |

## Additional Verification
- **All-Pairs Dijkstra vs. A* Equivalence:** All **1,122** ordered `(origin, destination)` node pairs (`34 × 33`) returned `route_found` with identical optimal distance within `0.02 m` tolerance.
- **Precomputed Preview Index:** `datasets/gis/processed/precomputed_routes.json` (`1,122` pairs, `117.1 KB`, geometry reconstructed dynamically from `roads.geojson` without duplicating coordinates).
- **Demo B Note:** On this topology, excluding the single narrow lane `R-011` produces the same `1,269.20 m` paved bypass (`R-001, R-002, R-003, R-004, R-012, R-013`) as excluding all lanes `< 2.5 m` in Phase 1.
- **Demo C Delta:** Excluding `R-027` increases distance from `976.63 m` to `1,045.26 m` (**+68.63 m**) and successfully avoids `R-027`.
- **Spatial Snapping Sample:** `(85.8240, 20.2934)` → nearest node `N-004` (`0.0 m`), nearest segment `R-003` (`0.0 m`, fraction `1.0`).
