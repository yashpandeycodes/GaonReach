# GaonReach — GIS Integration Audit (Member 4 Remote Branch Inspection)

> **Audit Basis:** Strictly read-only Git inspection of `origin/feature/gis-routing`.
> **No files on Member 4's branch were modified, checked out, merged, or copied.**
> **Shared contracts are NOT finalized in Phase 0A; unresolved conflicts are documented here for Phase 0B alignment.**

---

## 1. Inspected Branch & Commit Metadata

- **Remote Branch:** `origin/feature/gis-routing`
- **Head Commit SHA:** `ee964df85f408dc15bae6130cb80e250d9f16150` (`feat(gis): build synthetic village network, geospatial datasets and scenario validation`)
- **Parent Commit SHA:** `6b1f539` (`chore(gis): initialize Member 4 geospatial and routing foundation`)
- **Inspection Method:** `git ls-tree -r --name-only origin/feature/gis-routing` and `git show origin/feature/gis-routing:<path>`

---

## 2. Existing Directory Structure on `origin/feature/gis-routing`

Member 4 has established files strictly within Member 4-owned paths:
- `backend/app/routing/` (`__init__.py`, `constants.py`, `exceptions.py`, `interfaces.py`, `dataset_loader.py`, `requirements-routing.txt`, `data_generation/{__init__.py,geometry_utils.py,scenario_generator.py,validation.py,village_generator.py}`)
- `backend/tests/routing/` (`__init__.py`, `test_dataset_generation.py`, `test_dataset_geometry.py`, `test_dataset_loader.py`, `test_dataset_topology.py`, `test_scenario_data.py`)
- `datasets/gis/` (`raw/`, `synthetic/`, `processed/`, `scenarios/`)
- `docs/routing/` (`ARCHITECTURE.md`, `DATA_CONTRACT_PROPOSAL.md`, `DATASET_GUIDE.md`, `DEMO_SCENARIOS.md`, `DEVELOPMENT_PROGRESS.md`, `INTEGRATION_REQUIREMENTS.md`, `MEMBER4_CONTEXT.md`, `dataset-preview.html`)
- `frontend/src/components/maps/` (`.gitkeep`)
- `frontend/src/gis/` (`constants/`, `hooks/`, `layers/`, `types/`, `utils/` with `.gitkeep`)

---

## 3. Existing Geographic Datasets

All datasets represent a synthetic pilot village (**Anandapur Demo Village**, `V-001`, fictional coordinates inspired by rural Khordha/Bhubaneswar, Odisha):

### Synthetic Source Files (`datasets/gis/synthetic/`)
- `village.json`: Village metadata, provenance, bounding box, center, reference timestamp (`2026-12-30T10:00:00+05:30`).
- `nodes.geojson`: 34 `Point` features (`N-001` through `N-034`).
- `roads.geojson`: 48 `LineString` features (`R-001` through `R-048`), total length `9853.61` m (`network_summary.json`).
- `facilities.geojson`: 8 `Point` features (`F-001` through `F-008`), building points offset from `access_node_id`.
- `landmarks.geojson`: 10 `Point` features (`L-001` through `L-010`), including `local_aliases` and `hindi_aliases`.
- `residential_access.geojson`: 12 anonymous `Point` features (`H-001` through `H-012`), `Household Access A–L`.
- `observations.json`: 10 baseline synthetic observations (`OBS-001` through `OBS-010`), covering `normal`, `potholes`, `damaged`, `waterlogging`, `muddy`, `obstruction`, stale/unknown (`R-016`, `R-019`), and disputed/conflicting (`R-027`).
- `dataset_metadata.json`: Version `1.0.0`, seed `42`, feature counts, `narrow_road_demo_threshold_m: 2.5`.

### Processed Outputs (`datasets/gis/processed/`)
- `village_network.geojson`: Combined `FeatureCollection` containing 112 unique features distinguished by `properties.feature_type` (`road`, `node`, `facility`, `landmark`, `residential_access`).
- `network_summary.json`: Computed topology and demo validation metrics (1 connected component, 15 independent cycles, 6 critical bridge segments: `R-001`, `R-007`, `R-016`, `R-035`, `R-046`, `R-047`, and validation checks `demo_a`–`demo_e`).

### Scenario Files (`datasets/gis/scenarios/`)
- `normal.json` (`SC-001`, `scenario_type: "normal"`)
- `heavy_rain.json` (`SC-002`, `scenario_type: "heavy_rain"`)
- `localized_waterlogging.json` (`SC-003`, `scenario_type: "waterlogging"`)
- `bridge_closure.json` (`SC-004`, `scenario_type: "custom_closure"`)
- `restricted_final_lane.json` (`SC-005`, `scenario_type: "custom_closure"`)

---

## 4. Available Schemas & Identifier Conventions

### A. Observed Dataset GeoJSON/JSON Properties (Phase 1 Actual Files)
- **Village (`village.json`):** `village_id` (`"V-001"`), `name`, `state`, `country`, `crs` (`"EPSG:4326"`), `coordinate_order` (`["longitude", "latitude"]`), `is_synthetic`, `provenance`, `disclaimer`, `reference_timestamp`, `center`, `bounding_box`.
- **Nodes (`nodes.geojson`):** `id` (`"N-001"`..`"N-034"`), `village_id`, `name`, `node_type` (`entrance`, `junction`, `residential_access`, `facility_access`, `landmark`, `bridge`, `dead_end`, `handover_candidate`), `is_entry_point`, `is_handover_candidate`, `source`, `verification_status`.
- **Roads (`roads.geojson`):** `id` (`"R-001"`..`"R-048"`), `village_id`, `name`, `start_node_id`, `end_node_id`, `length_m`, `width_m`, `surface` (`paved`, `concrete`, `gravel`, `dirt`, `mixed`), `road_type` (`approach_road`, `main_road`, `secondary_road`, `residential_lane`, `service_road`, `agricultural_road`, `bridge`), `condition`, `is_bidirectional`, `is_bridge`, `waterlogging_prone`, `drainage_quality`, `source`, `verification_status`.
- **Facilities (`facilities.geojson`):** `id` (`"F-001"`..`"F-008"`), `village_id`, `name`, `category` (e.g., `health_centre`, `school`), `access_node_id`, `description`, `accessibility_metadata`, `source`, `verification_status`.
- **Landmarks (`landmarks.geojson`):** `id` (`"L-001"`..`"L-010"`), `village_id`, `name`, `local_aliases`, `hindi_aliases`, `category`, `node_id`, `description`, `source`, `verification_status`.
- **Residential Access (`residential_access.geojson`):** `id` (`"H-001"`..`"H-012"`), `village_id`, `name`, `node_id`, `cluster`, `source`, `verification_status`.
- **Observations (`observations.json`):** `observation_id` (`"OBS-001"`..`"OBS-010"`), `segment_id`, `condition`, `severity`, `observed_at`, `source_type` (`community_report`, `voice_report_placeholder`, `historical_placeholder`), `verification_state` (`simulated_verified`, `unverified`, `disputed`, `stale`), `description`, `is_synthetic`.
- **Scenarios (`scenarios/*.json`):** `scenario_id` (`"SC-001"`..`"SC-005"`), `village_id`, `name`, `scenario_type`, `is_simulation`, `provenance`, `reference_timestamp`, `description`, `explanation`, `parameters`, `affected_segments` (list of `{segment_id, condition, closed, severity, reason}`).

### B. Proposed Pydantic Models (`backend/app/routing/interfaces.py`)
Defines `extra="forbid"` Pydantic v2 models:
- `GeoJSONPoint`, `GeoJSONLineString`
- `RoadNode` (uses `node_id`, `node_type: Literal["intersection", "endpoint", "landmark", "facility", "boundary"]`, `provenance`, `verification_status`, `updated_at`)
- `RoadSegment` (uses `segment_id`, `from_node_id`, `to_node_id`, `bidirectional`, `length_m`, `width_m`, `surface`, `condition`, `is_closed_confirmed`, `provenance`, `verification_status`, `confidence`, `observed_at`, `updated_at`)
- `VehicleSuitabilityAssessment`, `NearestSegmentMatch`, `RouteCalculationRequest`, `AlternativeRoute`, `RouteCalculationResponse`, `NoSupportedRouteResponse`, `SimulationRequest`, `SimulationResponse`, `HandoverPointResult`, `BottleneckAnalysisResult`
- `RoutingEngineProtocol` (`build_road_graph`, `find_nearest_segment`, `calculate_shortest_route`, `calculate_vehicle_route`, `calculate_alternative_routes`, `simulate_monsoon`, `find_handover_point`, `analyse_bottlenecks`)

---

## 5. Geometry, Coordinate & Data Type Conventions

- **CRS:** Strictly `EPSG:4326` (WGS84).
- **Coordinate Order:** `[longitude, latitude]`.
  - Pilot village center: `[85.8259, 20.2938]`
  - Pilot village bounding box: `[85.8185, 20.2882, 85.8333, 20.2994]`
- **Units:** Metres (`length_m`, `width_m`, `distance_m`, `total_distance_m`, `remaining_distance_m`); geodesic segment lengths computed with `pyproj.Geod(ellps="WGS84")`.
- **Timestamps:** Observed files use ISO 8601 with explicit `+05:30` offset (`2026-12-30T10:00:00+05:30`).
- **Vehicle Categories (`VehicleCategory`):** `ambulance`, `car`, `two_wheeler`, `fire_truck`.
- **Road Conditions (`RoadCondition`):** `normal`, `potholes`, `damaged`, `muddy`, `waterlogging`, `obstruction`, `unknown`.
- **Simulation Scenarios (`SimulationScenario`):** `normal`, `heavy_rain`, `waterlogging`, `custom_closure`.
- **Provenance (`DataProvenance`):** `observed`, `simulated`, `ai_inferred`, `verified`, `synthetic`, `unknown`.
- **Verification Status (`VerificationStatus`):** `unverified`, `pending_review`, `community_reported`, `confirmed`, `disputed`.

---

## 6. Existing Python Interfaces & Dependencies

- **Package Exports (`backend/app/routing/__init__.py`):** Exports constants/enums, `RoutingError` exception hierarchy (`backend/app/routing/exceptions.py`), Pydantic v2 data models, and `RoutingEngineProtocol` (`backend/app/routing/interfaces.py`).
- **FastAPI-free Loader (`backend/app/routing/dataset_loader.py`):** Exposes `load_village()`, `load_nodes()`, `load_roads()`, `load_facilities()`, `load_landmarks()`, `load_residential_access()`, `load_observations()`, `load_scenario()`, `load_complete_network()`.
- **Routing Runtime Dependencies (`backend/app/routing/requirements-routing.txt`):**
  - `networkx>=3.3,<4.0`
  - `shapely>=2.0.6,<3.0`
  - `pyproj>=3.7.0,<4.0`
  - `pydantic>=2.9.0,<3.0`
  - Dev/test note: `pytest>=8.3.0,<10.0`

---

## 7. Database Import Requirements (from `docs/routing/INTEGRATION_REQUIREMENTS.md`)

- Reuse `app.routing.dataset_loader` to seed PostGIS tables from `datasets/gis/synthetic/` and `datasets/gis/scenarios/` without duplicating geometry parsing.
- Store `Point` (`4326`) for nodes/facilities/landmarks/residential access and `LineString` (`4326`) for roads.
- Preserve `source: "synthetic"` / `is_synthetic: true` flags during database import so demo seed data is never conflated with real field observations.
- Never write simulation payloads (`is_simulated: true` / `provenance: "simulated"`) back into live `road_segments` records.

---

## 8. Potential Schema & Integration Conflicts (Observed)

1. **Identifier Format Mismatch:**
   - `docs/routing/DATA_CONTRACT_PROPOSAL.md` illustrates lowercase slug IDs (`node_001`, `seg_001`, `fac_phc_01`, `lmk_001`), whereas Phase 1 datasets in `datasets/gis/` use uppercase hyphenated IDs (`V-001`, `N-001`, `R-001`, `F-001`, `L-001`, `H-001`, `OBS-001`, `SC-001`).
2. **Dataset GeoJSON Properties vs. `interfaces.py` (`extra="forbid"`):**
   - `nodes.geojson` uses `id`, `village_id`, `is_entry_point`, `is_handover_candidate`, `source`, and `node_type` values (`entrance`, `junction`, `residential_access`, `facility_access`, `bridge`, `dead_end`, `handover_candidate`). `interfaces.RoadNode` expects `node_id`, `provenance`, `updated_at`, and `node_type` in `{"intersection", "endpoint", "landmark", "facility", "boundary"}`.
   - `roads.geojson` uses `id`, `start_node_id`, `end_node_id`, `is_bidirectional`, `is_bridge`, `road_type`, `waterlogging_prone`, `drainage_quality`, `source`. `interfaces.RoadSegment` expects `segment_id`, `from_node_id`, `to_node_id`, `bidirectional`, `provenance`, `is_closed_confirmed`, `confidence`, `observed_at`, `updated_at`.
   - Direct instantiation of `RoadNode` or `RoadSegment` from raw `nodes.geojson` / `roads.geojson` properties will currently fail Pydantic validation due to field renames, enum differences, and `extra="forbid"`.
3. **Observation Schema Differences:**
   - `observations.json` uses `source_type` and `verification_state` (`simulated_verified`, `unverified`, `disputed`, `stale`), whereas `constants.VerificationStatus` defines `unverified`, `pending_review`, `community_reported`, `confirmed`, `disputed`.
4. **Scenario JSON vs. `SimulationRequest`:**
   - `datasets/gis/scenarios/*.json` uses `scenario_type`, `is_simulation`, and `affected_segments` (objects with `{segment_id, condition, closed, severity, reason}`), while `interfaces.SimulationRequest` uses `scenario`, `vehicle`, `affected_segment_ids`, and `custom_closed_segment_ids`.
5. **Public API Path Disagreement (`README.md` vs. `INTEGRATION_REQUIREMENTS.md`):**
   - Root `README.md` lists `/api/v1/villages`, `/api/v1/villages/{id}/roads`, `/api/v1/villages/{id}/facilities`, `/api/v1/routes/calculate`, `/api/v1/simulations/monsoon`, `/api/v1/villages/{id}/bottlenecks`.
   - Member 4's `INTEGRATION_REQUIREMENTS.md` proposes `/api/v1/gis/network`, `/api/v1/gis/facilities`, `/api/v1/routing/calculate`, `/api/v1/routing/simulate`, `/api/v1/routing/handover`, `/api/v1/routing/bottlenecks`.
6. **Timestamp Offset Convention:**
   - GIS datasets and examples use `+05:30` (`2026-12-30T10:00:00+05:30`), while backend contract standards target ISO 8601 UTC (`Z` / `+00:00`). Both are timezone-aware and compatible in PostgreSQL `timestamptz`, but API JSON serialization needs one canonical standard.

---

## 9. Missing or Undecided Information

- **Member 3 AI/ML Contracts:** `backend/app/intelligence/` and `docs/intelligence/` do not exist on `feature/backend` or `origin/feature/gis-routing`. `VehicleSuitabilityAssessment` is proposed by Member 4, not yet confirmed by Member 3.
- **Village Scoping on Routing Contracts:** `RouteCalculationRequest`, `SimulationRequest`, and `BottleneckAnalysisResult` in `interfaces.py` do not include a `village_id` field yet (even though datasets are village-scoped via `V-001`).
- **Missing Routing Pydantic Models for Facilities/Landmarks:** `interfaces.py` models `RoadNode` and `RoadSegment`, but does not yet define Pydantic models for `Village`, `Facility`, `Landmark`, or `ResidentialAccess`.
- **Database Primary Key & Surface Enum Strategy:** Undecided whether PostGIS tables use external string IDs (`N-001`, `R-001`) directly as primary keys or UUIDs with unique `(village_id, code)` keys, and whether `surface` is a strict enum (`paved`, `concrete`, `gravel`, `dirt`, `mixed`) or nullable text.

---

## 10. Questions Requiring Member 4 Confirmation (Phase 0B)

1. Should canonical IDs across APIs and PostGIS standardize on the Phase 1 dataset pattern (`V-001`, `N-001`, `R-001`, `F-001`, `L-001`, `H-001`) rather than the earlier `DATA_CONTRACT_PROPOSAL.md` slug examples (`node_001`, `seg_001`)?
2. Will Member 4 add an adapter/mapper from `datasets/gis/synthetic/` properties to `interfaces.RoadNode` / `RoadSegment`, or align `interfaces.py` field names and `node_type` literals with `nodes.geojson` / `roads.geojson`?
3. Should routing/simulation/bottleneck endpoints adopt the `README.md` paths (`/api/v1/routes/calculate`, `/api/v1/simulations/monsoon`, `/api/v1/villages/{id}/bottlenecks`) with `village_id` scoping, or the `/api/v1/routing/*` paths in `INTEGRATION_REQUIREMENTS.md`?
4. Can `interfaces.py` accept `village_id` on `RouteCalculationRequest`, `SimulationRequest`, and `BottleneckAnalysisResult` for multi-village database readiness?
5. Should `VerificationStatus` include `stale` (present in `observations.json`), or should `stale` remain strictly a `freshness_status` attribute?

---

## 11. Recommendations for Phase 0B

1. **Ratify One Canonical ID & Property Mapping:** Standardize field names (`segment_id` vs `id`, `from_node_id` vs `start_node_id`, `bidirectional` vs `is_bidirectional`) and `node_type` values in `contracts/` before writing SQLAlchemy models or seed scripts.
2. **Unify Endpoint Paths:** Reconcile `README.md` and `INTEGRATION_REQUIREMENTS.md` into one authoritative `/api/v1` endpoint table in `contracts/`.
3. **Standardize UTC Serialization:** Accept any timezone-aware ISO 8601 input (including `+05:30`) in Pydantic/PostGIS and serialize API responses in ISO 8601 UTC (`Z`).
4. **Coordinate Cross-Team Review:** Hold a brief contract alignment with Member 1, Member 3, and Member 4 before starting Phase 1/Phase 2 code.
