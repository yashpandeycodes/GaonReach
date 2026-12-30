# GaonReach — GIS & Routing Architecture

This document describes the planned architecture for Member 4's geospatial processing, routing engine, Monsoon Reachability Simulator, vulnerability analysis, and MapLibre visualisation layers.

## 1. High-Level Pipeline

```mermaid
flowchart LR
    A["Village GIS Dataset\n(GeoJSON / OSM / Synthetic)"] --> B["Data Validation\n(Pydantic + Shapely + PyProj)"]
    B --> C["Graph Construction\n(NetworkX MultiDiGraph / DiGraph)"]
    D["Vehicle Suitability Input\n(Member 3 AI/ML Assessments)"] --> E["Routing Engine\n(Dijkstra / A* / Alternatives)"]
    C --> E
    C --> F["Simulation Engine\n(Monsoon & Closure Overlays)"]
    D --> F
    F --> E
    F --> G["Accessibility & Bottleneck Analysis\n(Components, Bridges, Handover)"]
    E --> H["Route & Accessibility Results\n(Validated GeoJSON Payloads)"]
    G --> H
    H --> I["MapLibre Visualisation\n(frontend/src/components/maps & gis)"]
```

## 2. Backend vs. Frontend Separation

| Layer | Directory | Responsibility | Key Technologies |
|---|---|---|---|
| **Backend Computation** | `backend/app/routing/` | GeoJSON parsing, topology validation, metric projection, graph building, snapping, Dijkstra/A* routing, vehicle weighting, alternative routes, monsoon scenario overlays, handover points, bottleneck analysis | Python 3.11+, NetworkX, Shapely, PyProj, Pydantic v2 |
| **API Transport (Member 2)** | `backend/app/api/` *(read-only for M4)* | HTTP validation, auth, database persistence, calling `backend/app/routing/` functions, returning JSON/GeoJSON responses | FastAPI, PostgreSQL/PostGIS |
| **Frontend GIS Utilities** | `frontend/src/gis/` | TypeScript GeoJSON types, layer style builders, map state hooks, coordinate formatting, legend constants | TypeScript, GeoJSON types, Turf.js (if needed) |
| **Frontend Map Rendering** | `frontend/src/components/maps/` | Interactive MapLibre GL JS canvas, road/route/closure/facility/bottleneck layers, popups, origin/destination picking, simulation visual overlays | React, MapLibre GL JS, Lucide React |

No routing graph algorithms run in the browser. No map rendering logic lives in the backend.

## 3. Planned Subsystems

### A. Geospatial Data Ingestion
- Source datasets live in `datasets/gis/`:
  - `raw/`: Unmodified OpenStreetMap or reference extracts.
  - `processed/`: Cleaned, snapped, topologically valid village networks.
  - `synthetic/`: Clearly labelled (`provenance: "synthetic"`) pilot village datasets for hackathon demonstration.
  - `scenarios/`: Scenario overlay definitions (`normal`, `heavy_rain`, `waterlogging`, `custom_closure`).
- Future ingestion accepts either static GeoJSON files or database payloads served by Member 2.

### B. GeoJSON Parsing
- Strict WGS84 (`EPSG:4326`) enforcement with `[longitude, latitude]` coordinate ordering.
- Pydantic v2 schema validation rejects malformed coordinates, missing stable IDs, or non-positive lengths/widths.
- Geometry parsing uses Shapely to ensure `Point` and `LineString` geometries are valid and non-empty.

### C. Network Validation
- Verifies every segment's `from_node_id` and `to_node_id` exist in the node set.
- Flags duplicate IDs, zero-length edges, self-loops, disconnected islands, and missing attributes (`width_m`, `surface`, `condition`).
- Missing values remain `null` or `unknown` — validation never invents default passability or verified status.

### D. Road Graph Generation
- Builds a directed NetworkX graph representing bidirectional roads as paired edges and one-way segments as single directed edges.
- Uses PyProj to compute metric lengths/snap distances accurately in a local projected CRS (e.g., appropriate UTM zone for the pilot village) while keeping public geometries in WGS84.
- Node and edge metadata store provenance, verification status, confidence, condition, and confirmed closure flags.

### E. Vehicle-Specific Routing
- Baseline shortest path uses **Dijkstra** (or **A*** with a geodesic heuristic when beneficial) weighted by segment distance in metres.
- Vehicle-aware routing layers dynamic edge costs and hard exclusions on top of the base graph:
  - **Hard blocks:** confirmed closures (`is_closed_confirmed: true`), explicit `avoid_segment_ids`, or `passability: "impassable"` for the requested vehicle from Member 3.
  - **Soft penalties & uncertainty flags:** `potholes`, `damaged`, `muddy`, `waterlogging`, `caution`, stale evidence, or `unknown` condition surface as ranked trade-offs and explicit `uncertainty_flags` in the response.
- If no valid path exists, the engine returns `NoSupportedRouteResponse` with a machine-readable `reason_code` and `blocking_segment_ids`.

### F. Alternative Route Generation
- Computes up to `max_alternatives` distinct paths (e.g., iterative edge-penalty / Yen-style k-shortest simple paths) with similarity ratios so near-identical detours are filtered or clearly labelled.
- Exposes condition summaries and uncertainty flags per alternative so emergency dispatchers and citizens can compare trade-offs.

### G. Scenario-Based Simulation (Monsoon Reachability Simulator)
- Clones or overlays the base graph non-destructively so live/verified data is never altered.
- Applies scenario definitions (`normal`, `heavy_rain`, `waterlogging`, `custom_closure`) and user-selected closures.
- Computes reachability diffs against the baseline graph: affected segments, closed segments, connected component count, newly isolated nodes, and unreachable essential facilities.
- All outputs explicitly include `provenance: "simulated"` and `is_simulated: true`.

### H. Accessibility & Bottleneck Analysis
- **Connected-component analysis:** identifies isolated hamlets and facilities unreachable from emergency hubs.
- **Bridge & articulation-point detection:** uses graph theory (NetworkX bridges and articulation points on undirected projection) to flag single-point-of-failure segments and nodes.
- **Emergency handover point detection:** when a primary vehicle (e.g., `ambulance` or `fire_truck`) cannot complete the route, identifies the furthest reachable node/segment along the frontier and computes the remaining distance for secondary transfer (e.g., `two_wheeler` or foot handover — labelled as suggested, not guaranteed safe).

### I. Map Rendering (Frontend)
- Modular MapLibre GL JS components under `frontend/src/components/maps/`.
- Dedicated GeoJSON source & layer builders under `frontend/src/gis/layers/`:
  - Base road network styled by condition / verification status (solid vs. dashed for uncertain/simulated).
  - Primary route and selectable alternative routes.
  - Scenario overlay layer (waterlogging, heavy rain impact, confirmed closures).
  - Critical bottlenecks, articulation nodes, and emergency handover marker.
  - Landmarks and essential facilities (PHC/hospital, school, shelter, panchayat office).
- Interactive callbacks allow Member 1's pages to capture origin/destination clicks, hovered/selected segments, and route selection without coupling to global app state.
- **Phase 2 Implementation Status:** Completed across `frontend/src/gis/` (`types`, `constants`, `utils`, `layers`, `hooks`, `data`) and `frontend/src/components/maps/` (`VillageMap`, `RoadLayer`, `FacilityLayer`, `LandmarkLayer`, `ResidentialLayer`, `RouteLayer`, `SimulationLayer`, `MapControls`, `MapLegend`, `MapToolbar`, `MapPopup`, `RoadDetailsPanel`, `MapSearch`, `LocationMarker`, `MapLoadingState`, `MapErrorState`, `MapPreview`). Includes automatic offline basemap fallback if external OSM raster tiles fail.

### J. Integration with Member 2 and Member 3
- **Member 2 (FastAPI + PostGIS):** imports `backend/app/routing/` inside API route handlers, supplies road nodes/segments/facilities from PostGIS, and returns Member 4's Pydantic responses directly as JSON/GeoJSON.
- **Member 3 (AI/ML):** supplies `VehicleSuitabilityAssessment` objects keyed by `(segment_id, vehicle)` with condition, restriction codes, freshness, confidence, and human-readable explanations. Missing assessments default to `unknown` rather than assumed `passable`.
- **Phase 4 Implementation Status:** Vehicle-aware routing, configurable `VehicleProfile` registry, `SuitabilityAdapter` (+ `MockSuitabilityProvider`), `ConstraintEngine` (`shortest_distance`, `vehicle_aware`, `evidence_strict`), length-scaled `edge_cost`, deterministic `route_explanation`, `compare_routes`, and `compare_vehicles` are implemented in `backend/app/routing/`.
- **Phase 5 Implementation Status:** Yen's K-shortest loopless alternatives on `MultiDiGraph` (`alternatives.py`), distance-weighted diversity (`route_diversity.py`), deterministic ranking (`route_ranking.py`), directed reachability (`reachability.py`), boundary detection (`access_boundary.py`), emergency handover evaluation (`handover.py`), and unified `analyse_accessibility` (`accessibility_analysis.py`) are implemented in `backend/app/routing/`.
- **Phase 6 Implementation Status:** Non-destructive `MonsoonSimulator` (`backend/app/routing/simulation/`) is implemented with synthetic vulnerability scoring, monotonic condition transitions, village-wide accessibility metrics, isolated cluster detection, and GeoJSON overlay exports.
- **Phase 7 Implementation Status:** `backend/app/routing/infrastructure/` analyzes physical multigraph bridges, articulation junctions, edge betweenness, directed vehicle/scenario-specific failure impact, detours, redundancy, priority scores, and simulated restoration. It reuses the established vehicle filter and simulation overrides, leaves source graphs unchanged, and exports GeoJSON/JSON decision-support layers. Pair restoration search is capped at 12 candidate roads and 66 combinations. Results use synthetic pilot data and are not engineering or maintenance directives.
- **Phase 7 Integration Status:** Typed Python results, CLI, generated fixtures, and Member 1/2 guides are present. API route registration and frontend visualization remain owned by Members 2 and 1, respectively. See `INFRASTRUCTURE_ENGINE_GUIDE.md`, `INFRASTRUCTURE_API_GUIDE.md`, `INFRASTRUCTURE_UI_GUIDE.md`, and `PHASE7_RESULTS.md`.
