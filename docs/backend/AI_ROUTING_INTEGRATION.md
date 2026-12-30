# GaonReach — AI, Emergency Routing & Monsoon Simulation Integration (`Phases 6 + 7`)

> **Scope:** Phase 6 (`POST /api/v1/ai/{vision,voice,passability}`) and Phase 7 (`POST /api/v1/routes/{calculate,handover}`, `GET /api/v1/simulations/scenarios`, `POST /api/v1/simulations/monsoon`) implemented on branch `feature/backend`.
> **Integration Status:** Typed adapters and API endpoints are implemented and wired into FastAPI; runtime teammate packages (`backend/app/intelligence/`, `backend/app/routing/`, `datasets/gis/scenarios/`) currently reside on `origin/main` (`85f643c`), `origin/yash` (`46f9a70`), and `origin/feature/gis-routing` (`ae4857a`) and have **not yet been merged** into `feature/backend`. When absent, FastAPI boots cleanly and affected routes fail safely with HTTP `503` (`AI_SERVICE_UNAVAILABLE` / `ROUTING_SERVICE_UNAVAILABLE`). Automated `pytest` and live execution remain deferred per developer request.

---

## 1. Runtime Endpoints Added (`7` Operations -> `21` Total `/api/v1` Operations)

| Phase | Method & Path | Operation ID | Authorization |
|---|---|---|---|
| Phase 6 | `POST /api/v1/ai/vision` | `analyzeRoadImage` | Report owner, `emergency_responder`, or `administrator` (`Cache-Control: no-store`) |
| Phase 6 | `POST /api/v1/ai/voice` | `analyzeVoiceReport` | Report owner, `emergency_responder`, or `administrator` (`Cache-Control: no-store`) |
| Phase 6 | `POST /api/v1/ai/passability` | `estimateVehiclePassability` | `emergency_responder` or `administrator` |
| Phase 7 | `POST /api/v1/routes/calculate` | `calculateRoute` | Conditional: public landmarks/facilities/synthetic demo public; non-synthetic residential restricted (`401`/`403`) |
| Phase 7 | `POST /api/v1/routes/handover` | `calculateHandoverPoint` | Conditional: non-synthetic residential requires `emergency_responder` or `administrator` |
| Phase 7 | `GET /api/v1/simulations/scenarios` | `listSimulationScenarios` | Public (validates `village_id` against PostgreSQL `404`) |
| Phase 7 | `POST /api/v1/simulations/monsoon` | `runMonsoonSimulation` | Conditional: redacts non-synthetic `residential_access` nodes for public callers |

---

## 2. Teammate Integration Requirements & Dependencies

- **Member 3 (`backend/app/intelligence/`, `origin/yash` @ `46f9a70`, also on `origin/main` @ `85f643c`):**
  - Service entry point: `app.intelligence.GaonReachIntelligenceService` (`analyze_image`, `transcribe_and_extract`, `assess_vehicle_passability`, `assess_evidence`).
  - Temporary-file adapter in [intelligence_adapter.py](file:///d:/GaonReach/backend/app/integrations/intelligence_adapter.py) downloads private Supabase Storage objects in bounded chunks (`<= 10 MiB`), writes to a `0o700` temp directory, closes the descriptor before calling synchronous Member 3 functions on an AnyIO worker thread, and removes temp files in `finally`.
  - Required env vars (added as placeholders to [backend/.env.example](file:///d:/GaonReach/backend/.env.example)): `GEMINI_API_KEY`, `GAONREACH_VISION_MODEL`, `GAONREACH_VISION_TIMEOUT_SECONDS`, `GAONREACH_SPEECH_MODEL`, `GAONREACH_SPEECH_TIMEOUT_SECONDS`, plus backend safety toggle `FIRE_TRUCK_ALLOW_PROVISIONAL_PROFILE=false`.
- **Member 4 (`backend/app/routing/` & `datasets/gis/scenarios/`, `origin/feature/gis-routing` @ `ae4857a`, `origin/main` @ `85f643c`):**
  - Entry points: `RoadGraphBuilder.build_from_geojson`, `RoutingEngine`, `calculate_alternative_routes`, `find_handover_point`, `MonsoonSimulator.from_network_data`.
  - Python packages declared in [backend/requirements.txt](file:///d:/GaonReach/backend/requirements.txt): `networkx>=3.3,<4.0`, `shapely>=2.0.6,<3.0`, `pyproj>=3.7.0,<4.0` (plus Phase 5 fix `python-multipart>=0.0.12,<1.0`). Not yet installed into offline `backend/.venv`.
  - Scenarios directory configured via `GIS_SCENARIOS_DIR` (defaults to `datasets/gis/scenarios/`), restricted to the 5 allowlisted presets (`SC-001`..`SC-005`).

---

## 3. Canonical Enum, Suitability & Outcome Mappings

1. **Member 3 Passability -> Backend Contract (`intelligence_adapter.py`):**
   - `suitable -> passable`, `restricted -> caution`, `unsuitable -> impassable`, `unknown -> unknown`.
   - `fire_truck`: never silently equated to generic `TRUCK`; stays `unknown` unless `FIRE_TRUCK_ALLOW_PROVISIONAL_PROFILE=true` or a dedicated `fire_truck` profile is registered.
2. **Backend Contract -> Member 4 GIS (`routing_adapter.py`):**
   - Field rename `suitability -> passability` performed once in `build_member4_suitability_dicts()`.
   - Values: `passable -> suitable`, `caution -> caution`, `impassable -> unsuitable`, `unknown -> unknown`.
3. **Member 4 Routing Outcomes -> Canonical Contract:**
   - `route_found -> route_found`
   - Eligible `handover_candidate_available -> handover_available`
   - `no_supported_route` + `insufficient_evidence -> insufficient_evidence`
   - `no_supported_route` + other restrictions -> `no_feasible_route`
   - `same_location`: pending Phase 0B contract extension; currently rejects with explicit `400 VALIDATION_ERROR` rather than fabricating zero-length geometry.
4. **Scenarios (`routing_adapter.py`):**
   - `SC-003` (`localized_waterlogging.json`): `scenario_type="waterlogging"` in HTTP, `"localized_waterlogging"` in `simulation_history.scenario_type`.
   - `SC-004` (`bridge_closure.json`) & `SC-005` (`restricted_final_lane.json`): `scenario_type="custom_closure"` in HTTP, distinct `"bridge_closure"` / `"restricted_final_lane"` in DB.
   - Any legacy `rainfall_mm_hr` JSON parameter is mapped to `synthetic_severity_index` (`0–100`) so synthetic severity is never presented as measured `mm/hr`.

---

## 4. Pending Team Decisions & Deferred Verification

- Merge `origin/main` (or rebase teammate packages `backend/app/intelligence/`, `backend/app/routing/`, `datasets/gis/scenarios/`) and install `python-multipart`, `networkx`, `shapely`, `pyproj` into `backend/.venv`.
- Ratify `same_location` routing response contract and calibrated `fire_truck` physical profile.
- Frontend alignment (`origin/member1/frontend` @ `87dbb4c`): `simulations.service.ts` should pass `?village_id=V-001` when calling `GET /api/v1/simulations/scenarios` and unwrap `.scenarios` from `{ village_id, scenarios }`; add AI client calls (`/ai/vision`, `/ai/voice`, `/ai/passability`) and `POST /routes/handover` when wiring UI actions.
- All automated tests (`pytest`) and live DB/AI/Storage/Routing tests remain deferred for manual execution.
