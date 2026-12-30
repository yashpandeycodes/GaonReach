# GaonReach — GIS & Routing Integration Contract (Member 4)

> **Inspected Remote Branch:** `origin/feature/gis-routing` @ `4ddab18ec5a3c1baba1f3173aae31b94e2fcba22`
> **Prior Phase 1 Commit:** `ee964df85f408dc15bae6130cb80e250d9f16150`
> **Merge-Base Check (`HEAD` vs `origin/feature/gis-routing`):** No common merge base (`git merge-base` exit 1; disjoint histories, both touching `README.md`).

---

## 1. Inspected Member 4 Assets

### Python Routing Package (`backend/app/routing/`)
- `constants.py`: `VehicleCategory`, `SimulationScenario`, `RoadCondition`, `DataProvenance`, `VerificationStatus`.
- `interfaces.py`: `GeoJSONPoint`, `GeoJSONLineString`, `RoadNode`, `RoadSegment`, `VehicleSuitabilityAssessment`, `NearestSegmentMatch`, `RouteCalculationRequest`, `AlternativeRoute`, `RouteCalculationResponse`, `NoSupportedRouteResponse`, `SimulationRequest`, `SimulationResponse`, `HandoverPointResult`, `BottleneckAnalysisResult`, `RoutingEngineProtocol`.
- `dataset_loader.py`: `load_village`, `load_nodes`, `load_roads`, `load_facilities`, `load_landmarks`, `load_residential_access`, `load_observations`, `load_scenario`, `load_complete_network`.
- `exceptions.py`: `RoutingError`, `InvalidNetworkError`, `InvalidCoordinateError`, `RoadSegmentNotFoundError`, `InvalidVehicleError`, `InvalidScenarioError`.

### MapLibre Frontend Components (`frontend/src/components/maps/` & `frontend/src/gis/`)
- `VillageMap.tsx`: Consumes `VillageNetworkData`, `RouteOverlayItem[]`, `ScenarioOverlayConfig`, `SelectedLocation`, `selectedVehicle`, `mode`, `theme`.
- `RoadLayer.tsx` + `geojsonUtils.ts`: Uses `buildEnrichedRoadsGeoJSON(roads, observations, criticalSegmentIds)` expecting `properties.id`, `start_node_id`, `end_node_id`, `is_bidirectional`, `is_bridge`, `waterlogging_prone`, `drainage_quality`, `source`, `verification_status`.
- `SimulationLayer.tsx`: Uses `buildSimulationRoadsGeoJSON(roads, scenario)` expecting `scenario.affected_segments` (`segment_id`, `condition`, `closed`, `severity`, `reason`) and `scenario.disconnected_node_ids`.
- `RouteLayer.tsx`: Uses `RouteOverlayItem` (`id`, `label`, `role`, `geometry`, `segmentIds`, `totalDistanceM`, `isSimulated`, `explanation`, `uncertaintyFlags`).

---

## 2. Backend-to-Routing Boundary Rules

1. **Authoritative Assembly:** Frontend clients send `village_id`, `origin`, `destination`, `vehicle`, and optional `scenario_id` / `avoid_segment_ids`. Clients **never** send authoritative road graphs or suitability scores. Member 2 fetches PostGIS road nodes/segments + Member 3 suitability assessments and invokes `RoutingEngineProtocol` in-process.
2. **Adapter Boundary:** Member 2's repository/service layer maps between PostGIS/API payloads (preserving `VillageMap` GeoJSON keys) and `backend/app/routing/interfaces.py` (`RoadNode`, `RoadSegment`) as documented in [DATA_MAPPING.md](file:///d:/GaonReach/contracts/integration/DATA_MAPPING.md). Frontend client unwrapping (`.data`, `RouteOverlayItem` camelCase mapping, and `unreachable_facility_ids` -> `disconnected_facility_ids`) is documented in [FRONTEND_CONTRACT.md](file:///d:/GaonReach/contracts/integration/FRONTEND_CONTRACT.md).
3. **Compatibility Scope:** Phase 0B verifies **schema-level compatibility** and **documented adapter mappings** statically. **Actual runtime integration has NOT been tested yet** because FastAPI endpoints and `RoutingEngineProtocol` implementations are deferred to Phases 4 and 7.
4. **Residential Privacy Boundary:** Public routing/handover/simulation/bottleneck/node calls support public landmarks, essential facilities, public nodes, and explicitly synthetic demo destinations (`is_synthetic=true`); non-synthetic residential access queries or unredacted `residential_access` node disclosures require `emergency_responder` or `administrator` (`401`/`403`).
5. **Simulation Isolation:** `POST /api/v1/simulations/monsoon` passes scenario overlays non-destructively and always returns `is_simulated: true`, `is_simulation: true`, and `provenance: "simulated"`. Live PostGIS `road_segments` rows are never mutated.
6. **Domain No-Route Outcome:** `NoSupportedRouteResponse` (`status: "no_feasible_route"` / `"handover_available"` / `"insufficient_evidence"`) returns HTTP `200`, never HTTP `500`.

---

## 3. Git Ancestry & Merge Coordination Note

`feature/backend` (`0d079c7`) and `origin/feature/gis-routing` (`4ddab18`) currently share **no common Git commit ancestor** (`origin/feature/gis-routing` began from orphan commit `6b1f539` and later synced `README.md` in `61c14fc`). Before merging into `main` or integrating branches in Phase 2+, Member 4 should rebase `feature/gis-routing` onto `main` (or coordinate an `--allow-unrelated-histories` integration preserving `README.md` and strict Member 2/Member 4 directory ownership).
