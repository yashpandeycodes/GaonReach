# GaonReach — Cross-Team Integration Requirements

This document records dependencies and required integration changes that belong **outside** Member 4's permitted directories. Member 4 will **not** modify files owned by Member 1, Member 2, or Member 3 directly.

---

## 1. Member 1 Requirements (Frontend & UI/UX)

### Frontend Initialisation Status (Phase 0)
As of Phase 0, the GitHub repository (`yashpandeycodes/GaonReach`) was empty — no `frontend/` project configuration (`package.json`, lockfile, Next.js config) exists yet.

### Required Frontend Dependencies
Once Member 1 initializes the Next.js frontend, Member 4 requires the following packages in `frontend/package.json`:

| Package | Type | Purpose |
|---|---|---|
| `maplibre-gl` | Runtime | Interactive vector/GeoJSON map rendering (open-source, no mandatory API key for raster/custom styles) |
| `@types/geojson` | Dev / Types | Official TypeScript types for GeoJSON FeatureCollection, Point, LineString |
| `@turf/bbox` *(optional, as needed)* | Runtime | Bounding-box computation for auto-fitting village/route extents |
| `@turf/length` *(optional, as needed)* | Runtime | Lightweight client-side display formatting if needed (authoritative distances come from backend) |

#### Installation Commands (Use Whichever Package Manager Member 1 Configures)

- **If using `pnpm`:**
  ```bash
  pnpm add maplibre-gl @turf/bbox
  pnpm add -D @types/geojson
  ```
- **If using `npm`:**
  ```bash
  npm install maplibre-gl @turf/bbox
  npm install -D @types/geojson
  ```
- **If using `yarn`:**
  ```bash
  yarn add maplibre-gl @turf/bbox
  yarn add -D @types/geojson
  ```

> Note: Do not install `mapbox-gl` unless explicitly decided by the team; Member 4 builds on `maplibre-gl`. Also ensure MapLibre's CSS (`maplibre-gl/dist/maplibre-gl.css`) can be imported by Next.js / Tailwind.

### Map Component Integration Expectations
- Member 4's map components (`frontend/src/components/maps/`) will be client components (`"use client"`) compatible with Next.js App Router.
- Dynamic import with `{ ssr: false }` is recommended when embedding the map inside server-rendered pages if WebGL checks trigger during SSR.
- All map components will use **named props and callbacks** without importing Member 1's global store or API service files directly.

### Proposed Component Props (Subject to Alignment)
- `network: VillageNetworkFeatureCollection` — road segments and metadata
- `facilities?: FacilityFeatureCollection` — hospitals, shelters, schools, etc.
- `landmarks?: LandmarkFeatureCollection` — village reference points
- `primaryRoute?: RouteCalculationResponse | null`
- `alternativeRoutes?: AlternativeRoute[]`
- `simulation?: SimulationResponse | null`
- `bottlenecks?: BottleneckAnalysisResult | null`
- `handoverPoint?: HandoverPointResult | null`
- `selectedVehicle: VehicleCategory`
- `selectionMode?: "none" | "origin" | "destination"`
- `className?: string`

### Required Map Callbacks
- `onSelectOrigin?: (coords: [number, number]) => void` (`[longitude, latitude]`)
- `onSelectDestination?: (coords: [number, number]) => void` (`[longitude, latitude]`)
- `onSelectSegment?: (segmentId: string) => void`
- `onSelectRoute?: (routeId: string) => void`
- `onMapReady?: () => void`

### Map Container Sizing
- Parent container wrapping Member 4's map component **must** have an explicit height (e.g., `h-[500px]`, `h-full min-h-[420px]`, or flex-1 with bounded parent height). MapLibre collapses to `0px` height inside unsized containers.

### Origin/Destination Selection & Visual Rendering
- Member 1 owns page-level controls (vehicle selector, scenario toggle buttons, submit button, loading/error banners, accessibility dashboard cards).
- Member 4 owns rendering the map canvas, click-to-pick origin/destination pins, snapped-point lines, primary/alternative routes, simulated closures/waterlogging overlays, bottleneck highlights, handover point markers, and map legends/popups.
- UI must visually distinguish **simulated** results from **observed/verified** road evidence and show explicit empty/warning states for `no_supported_route`.

---

## 2. Member 2 Requirements (Backend & Database)

### Backend Initialisation Status (Phase 0)
As of Phase 0, the repository was empty — no `backend/app/main.py`, `backend/requirements.txt`, or database migrations exist yet.

### Backend Dependency Inclusion
Member 2 should merge the runtime dependencies listed in `backend/app/routing/requirements-routing.txt` into the shared `backend/requirements.txt` (do **not** add `pytest` to production requirements):

```text
networkx>=3.3,<4.0
shapely>=2.0.6,<3.0
pyproj>=3.7.0,<4.0
pydantic>=2.9.0,<3.0
```

### Routing Module Import Requirements
Once implemented (Phases 3–7), Member 2's FastAPI handlers will import directly from:

```python
from app.routing import (
    VehicleCategory,
    SimulationScenario,
    RoadCondition,
    RoadNode,
    RoadSegment,
    VehicleSuitabilityAssessment,
    RouteCalculationRequest,
    RouteCalculationResponse,
    NoSupportedRouteResponse,
    SimulationRequest,
    SimulationResponse,
    HandoverPointResult,
    BottleneckAnalysisResult,
    RoutingError,
)
```

*(Ensure `backend/` is on `PYTHONPATH` as standard for `app.main:app`.)*

### Expected Road-Network Data & Database Attributes (PostGIS)
Recommended PostGIS columns / properties aligned with `docs/routing/DATA_CONTRACT_PROPOSAL.md`:

- **Road Nodes (`road_nodes`):** `node_id` (PK, text), `geom` (`geometry(Point, 4326)`), `node_type`, `name`, `provenance`, `verification_status`, `updated_at` (`timestamptz`).
- **Road Segments (`road_segments`):** `segment_id` (PK, text), `from_node_id` (FK), `to_node_id` (FK), `bidirectional` (bool), `geom` (`geometry(LineString, 4326)`), `length_m` (float > 0), `width_m` (float, nullable), `surface` (text, nullable), `condition` (enum/text), `is_closed_confirmed` (bool, default false), `provenance`, `verification_status`, `confidence` (float 0..1, nullable), `observed_at` (`timestamptz`, nullable), `updated_at` (`timestamptz`, nullable).
- **Facilities / Landmarks:** stable string IDs, `geom` (`geometry(Point, 4326)`), nearest/linked `node_id` (nullable), category, name, provenance, verification status.

### Required Public Routing Endpoints (Proposal for FastAPI)
Member 2 owns FastAPI endpoint registration and error mapping:

| Method & Path | Purpose | Request / Response Contract |
|---|---|---|
| `GET /api/v1/gis/network` | Fetch village road network GeoJSON + metadata | Returns `VillageNetwork` / GeoJSON FeatureCollection |
| `GET /api/v1/gis/facilities` | Fetch essential facilities & landmarks | Returns GeoJSON FeatureCollection |
| `POST /api/v1/routing/calculate` | Compute vehicle-aware route + alternatives | `RouteCalculationRequest` -> `RouteCalculationResponse` or `NoSupportedRouteResponse` |
| `POST /api/v1/routing/simulate` | Run Monsoon Reachability Simulator overlay | `SimulationRequest` -> `SimulationResponse` |
| `POST /api/v1/routing/handover` | Compute emergency handover point | `RouteCalculationRequest` -> `HandoverPointResult` |
| `GET /api/v1/routing/bottlenecks` | Analyse critical bridges & articulation nodes | Query params (`scenario`, optional closures) -> `BottleneckAnalysisResult` |

### Exception-to-HTTP Mapping Suggestion
- `InvalidCoordinateError`, `InvalidVehicleError`, `InvalidScenarioError`, `InvalidNetworkError` -> HTTP `400` or `422`
- `RoadSegmentNotFoundError` -> HTTP `404`
- `RoutingError` (unexpected internal routing failure) -> HTTP `500`
- Valid "no supported route exists" outcome -> HTTP `200` with `NoSupportedRouteResponse` (`status: "no_supported_route"`) so UI renders an informative explanation rather than a generic crash.

### Expected GeoJSON Responses
- Always WGS84 (`EPSG:4326`) with `[longitude, latitude]`.
- Distance/width in metres.
- ISO 8601 timestamps with timezone.
- Simulation payloads must never be written back to live `road_segments` tables.

---

## 3. Member 3 Requirements (AI/ML Engine)

Member 4 consumes Member 3's output as `VehicleSuitabilityAssessment` records (see `backend/app/routing/interfaces.py` and `docs/routing/DATA_CONTRACT_PROPOSAL.md`).

### Required Fields per `(segment_id, vehicle)`
- **Vehicle-specific suitability (`passability`):** `"passable" | "caution" | "impassable" | "unknown"`.
- **Condition category (`condition`):** lowercase proposed identifier (`normal`, `potholes`, `damaged`, `muddy`, `waterlogging`, `obstruction`, `unknown`).
- **Restriction identifiers (`restriction_codes`):** list of machine-readable strings explaining why a vehicle is restricted (e.g., `["standing_water_reported", "soft_mud_surface"]`). Avoid encoding arbitrary unverified vehicle dimension cutoffs.
- **Evidence freshness:** `evidence_timestamp` (ISO 8601 with timezone) and `freshness_status` (`"fresh" | "aging" | "stale" | "unknown"`).
- **Confidence information:** optional float `0.0–1.0` (`null` if unavailable — do not fabricate `1.0`).
- **Verification status:** `"unverified" | "pending_review" | "community_reported" | "confirmed" | "disputed"`.
- **Human-readable explanation (`explanation`):** concise sentence explaining the restriction or caution for map popups and emergency responders.
- **Provenance:** typically `"ai_inferred"` (distinguished from `"observed"`, `"verified"`, or `"simulated"`).

### Missing / Uncertain Evidence Contract
- If Member 3 has **no** recent observation for a segment, either omit the record or emit `passability: "unknown"` with `condition: "unknown"`. Member 4 will flag it as uncertain rather than assuming it is verified safe.
- Do not emit confirmed closure flags from low-confidence AI predictions alone; confirmed closures must be verified separately.

---

## 4. Phase 1 Pilot Dataset Integration Details

All generated synthetic assets live in `datasets/gis/` (documented in `docs/routing/DATASET_GUIDE.md` and `docs/routing/DEMO_SCENARIOS.md`).

### For Member 1 (MapLibre Rendering)
- **Primary combined GeoJSON:** `datasets/gis/processed/village_network.geojson` (112 unique features with `properties.feature_type` in `{"road", "node", "facility", "landmark", "residential_access"}`).
- **Default map centre:** `[85.8259, 20.2938]` (`[longitude, latitude]`).
- **Default bounding box:** `[85.8185, 20.2882, 85.8333, 20.2994]`.
- **Summary stats:** `datasets/gis/processed/network_summary.json`.
- **Offline visual reference:** `docs/routing/dataset-preview.html`.

### For Member 2 (Database Seed & Loader)
- **Reusable loader (no FastAPI/DB dependency):** `backend/app/routing/dataset_loader.py` (`load_complete_network()`, `load_scenario()`, etc.).
- **Source files:** `datasets/gis/synthetic/{village.json,nodes.geojson,roads.geojson,facilities.geojson,landmarks.geojson,residential_access.geojson,observations.json}`.
- **Scenario files:** `datasets/gis/scenarios/{normal,heavy_rain,localized_waterlogging,bridge_closure,restricted_final_lane}.json`.
- **PostGIS CRS:** `EPSG:4326` (`Point` for nodes/facilities/landmarks/residential, `LineString` for roads).
- **Important:** Preserve `source: "synthetic"` / `is_synthetic: true` flags during seed import so demo records are never mistaken for live field data.

### For Member 3 (AI/ML Reference Data)
- **Road segment IDs:** `R-001` through `R-048` (physical attributes in `roads.geojson`: `width_m`, `surface`, `road_type`, `waterlogging_prone`, `drainage_quality`).
- **Voice-report landmark aliases:** `landmarks.geojson` includes `local_aliases` and `hindi_aliases` for entity matching.
- **Observation & edge-case examples:** `observations.json` (`OBS-001`–`OBS-010`) includes normal, potholes, damaged, waterlogging, muddy, obstruction, stale/unknown (`R-016`, `R-019`), and disputed/conflicting reports (`R-027`).

---

## 5. Phase 2 MapLibre Component Integration

- Full Member 1 integration guide with working code examples: `docs/routing/MAP_INTEGRATION_GUIDE.md`.
- Public exports: `frontend/src/components/maps/index.ts` (`VillageMap`, `MapPreview`, and all layer/control subcomponents).
- Isolated preview runner (does not touch `frontend/package.json`): `docs/routing/map-preview/`.
  - Launch command: `cd docs/routing/map-preview && npm run dev` (serves on `http://localhost:5178`).

---

## 6. Phase 3 Routing Engine Integration (Member 2)

- **Facade:** `from app.routing import RoutingEngine, to_frontend_route_overlay`
- **Build once on startup:** `engine = RoutingEngine.from_dataset()` (no FastAPI or DB dependency).
- **Per-request call:** `engine.shortest_route(origin_node_id, destination_node_id, algorithm="dijkstra"|"astar", excluded_segment_ids=...)`.
- **Frontend adapter:** `to_frontend_route_overlay(result)` converts snake_case backend output to `RouteOverlayItem` with `role: "reference"`.
- Full guide & measured results: `docs/routing/ROUTING_ENGINE_GUIDE.md`, `docs/routing/PHASE3_RESULTS.md`, and `docs/routing/ROUTING_BENCHMARK.md`.

---

## 7. Phase 4 Vehicle-Aware Routing Integration (Member 2 & Member 3)

- **Member 2:** Call `engine.vehicle_route(...)`, `engine.compare_routes(...)`, `engine.compare_vehicles(...)`, or `engine.calculate_vehicle_route(request, suitability)` (documented in `docs/routing/VEHICLE_ROUTING_GUIDE.md`).
- **Member 3:** Supply `VehicleSuitabilityAssessment` records (`passability`, `condition`, `restriction_codes`, `explanation`, `confidence`, `evidence_timestamp`, `freshness_status`). Missing records are flagged as uncertain rather than assumed safe.
- **Frontend:** No frontend files were modified in Phase 4 while Member 1 handles map rendering integration. Exported Phase 4 fixture is available at `datasets/gis/processed/demo_vehicle_routes.json`.

---

## 8. Phase 5 Alternative Routing & Handover Integration (Member 1 & Member 2)

- **Member 2:** Import `engine.alternative_routes(...)`, `engine.calculate_alternative_routes(request, suitability)`, `engine.reachable_network(...)`, `engine.access_boundary(...)`, `engine.find_handover_point(...)`, and `engine.analyse_accessibility(...)` from `app.routing`.
- **Member 1:** Exported sample JSON (`datasets/gis/processed/phase5/phase5_accessibility_export.json`) includes `RouteOverlayItem`-compatible `primary` and `alternative` overlays plus `handover_demo` (`handover_candidate`, `vehicle_route`, `remaining_network_distance_m`, `requires_human_confirmation`).
- Guides: `docs/routing/ALTERNATIVE_ROUTING_GUIDE.md`, `docs/routing/HANDOVER_INTELLIGENCE_GUIDE.md`, `docs/routing/PHASE5_RESULTS.md`.

---

## 9. Phase 6 Monsoon Reachability Simulator Integration

- **Member 1 (UI):** See `docs/routing/SIMULATOR_UI_INTEGRATION.md` and sample payloads in `datasets/gis/processed/simulations/`.
- **Member 2 (API):** See `docs/routing/SIMULATOR_API_INTEGRATION.md` (`POST /api/v1/simulations/monsoon`, `MonsoonSimulator`).

---

## 10. Phase 7 Infrastructure Vulnerability Integration

- **Engine ownership:** Member 4 provides the pure-Python engine and typed
  results in `backend/app/routing/infrastructure/`. No FastAPI, database, or
  frontend files were changed.
- **Member 2 (API):** Consider `POST /api/v1/routing/infrastructure/analyze`
  using `InfrastructureAnalysisRequest` and return
  `VillageInfrastructureSummary`. Validate the requested village and origin
  against the loaded graph; map existing `RoutingError` subclasses into the
  established API error envelope. Do not persist simulated overrides.
- **Member 3 (suitability):** Supply current
  `VehicleSuitabilityAssessment` records to `InfrastructureEngine.from_network_data`
  when the API builds an in-memory engine; missing evidence must remain
  uncertain under existing vehicle constraints.
- **Member 1 (UI):** Render
  `datasets/gis/processed/infrastructure/*.geojson` as map sources or consume
  the future API response. Preserve `is_simulation`/`is_simulated`, display
  the limitations, and explain that residential IDs are access points rather
  than population counts. See `INFRASTRUCTURE_UI_GUIDE.md`.
- **Shared interpretation:** Priority scores are configurable
  decision-support values, not probabilities or repair orders. Restoration and
  pair analysis are simulations only; the engine does not mutate source graphs
  or confirmed closures. Pair search is bounded to 12 roads and 66 pairs.
- **Guides/results:** `INFRASTRUCTURE_ENGINE_GUIDE.md`,
  `INFRASTRUCTURE_API_GUIDE.md`, `INFRASTRUCTURE_UI_GUIDE.md`, and
  `PHASE7_RESULTS.md`.


