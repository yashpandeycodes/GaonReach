# GaonReach — Routing Engine Guide (Phase 3)

## 1. Architecture & Graph Representation
`backend/app/routing/` implements a FastAPI-free, DB-free routing engine over a NetworkX **`MultiDiGraph`**:
- **Nodes:** unique string IDs storing `lon`, `lat`, `name`, `node_type`, `is_entry_point`, `is_handover_candidate`, `facility_ids`, and provenance.
- **Edges:** keyed strictly by physical `segment_id` so parallel roads never overwrite each other.
  - Bidirectional roads produce two directed edges `(u, v, seg_id)` and `(v, u, seg_id)` with `geometry_coords` reversed when `is_reverse=True`.
  - One-way roads produce only `(u, v, seg_id)`.
- **Immutability:** Input datasets are never mutated. Temporary exclusions use `nx.subgraph_view`.

## 2. Algorithms
- **Dijkstra (`algorithm="dijkstra"`):** optimizes `sum(segment.length_m)` with deterministic neighbor/edge tie-breaking.
- **A* (`algorithm="astar"`):** uses a WGS84 geodesic lower-bound heuristic scaled by `0.999` (`HEURISTIC_SAFETY_SCALE`) to guarantee strict admissibility under rounding in stored `length_m` values.

## 3. Spatial Matching
`spatial_matching.py` provides:
- `find_nearest_node(graph, [lon, lat], max_distance_m=350.0)`
- `find_nearest_segment(graph, [lon, lat], max_distance_m=350.0)` (uses PyProj local AEQD projection + Shapely `LineString.project()` across full geometry including intermediate vertices)
- `snap_location_to_network(graph, [lon, lat], max_distance_m=350.0)`

Locations beyond `max_distance_m` raise `InvalidCoordinateError` instead of silently snapping.

## 4. Usage Example (Member 2 Integration)
```python
from app.routing import RoutingEngine, to_frontend_route_overlay

# Build graph once on app startup
engine = RoutingEngine.from_dataset()

# Node-based shortest path
route = engine.shortest_route(
    origin_node_id="N-001",
    destination_node_id="N-022",
    algorithm="astar",
    excluded_segment_ids=["R-027"],
)

# Convert to frontend RouteOverlayItem (role="reference")
overlay = to_frontend_route_overlay(route)
```

## 5. Commands
```powershell
# Export precomputed routes & run benchmark
& "C:\volume d\hackethon\Gao\.venv-routing\Scripts\python.exe" -B -m backend.app.routing.demo_routing

# Run full pytest suite
$env:PYTHONPATH = "C:\volume d\hackethon\Gao\GaonReach\backend"
& "C:\volume d\hackethon\Gao\.venv-routing\Scripts\python.exe" -B -m pytest backend/tests/routing -v -p no:cacheprovider
```
