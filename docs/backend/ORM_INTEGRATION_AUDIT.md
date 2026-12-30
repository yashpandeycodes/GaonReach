# GaonReach — ORM & Cross-Team Integration Audit (`Phase 2C`)

> **Audit Scope:** Strictly read-only inspection of all remote teammate branches via Git (`git ls-tree`, `git show`, `git merge-base`). No teammate code was executed or modified.

---

## 1. Inspected Branches, Commit SHAs & Git Ancestry

> **Git Ancestry Resolution Verified:** `git merge-base origin/main origin/feature/gis-routing` and `git merge-base origin/feature/backend origin/feature/gis-routing` both resolve to `d628d91c399565f0a3c6d14bfb757d71e7d5fe85` (`origin/main`), resolving the previous unrelated-history blocker for Member 4's branch. The older `origin/member1/gis-rendering-fix` (`6ff3090`) remains on the prior orphan history (`git merge-base` exit `1`).

| Branch | Latest Commit SHA | Merge Base with `feature/backend` (`4f6230e`) | Ancestry Status |
|---|---|---|---|
| `origin/feature/backend` | `4f6230ee775ac3879a201a1a4e8c5c88052bad9` | Self | Active branch |
| `origin/main` | `d628d91c399565f0a3c6d14bfb757d71e7d5fe85` | `d628d91` | Direct ancestor |
| `origin/feature/gis-routing` | `ae4857a` (latest); `a44373f` | `d628d91` (`exit 0`) | **Shared ancestry verified** |
| `origin/member1/frontend` | `bc6c75a` (latest); `e66bbe6` | `d628d91` (`exit 0`) | Shared history via `main` |
| `origin/member1/gis-rendering-fix` | `6ff30902fff3cbdad890032deb22457b9bb90439` | None (`exit 1`) | Older orphan history (`feature/gis-routing` pre-rebase) |
| `origin/yash` (Member 3) | `46f9a70` (latest); `09f6a93` | `d628d91` (`exit 0`) | Shared history via `main` |

**Member 4 Commits Verified in Repository:**
- `a71740e`: NetworkX graph engine, Dijkstra, A*, `RoutingEngine`, spatial matching, GeoJSON serialization.
- `7d3c319`: MapLibre dasharray & road rendering fixes.
- `d49db0e`: Explainable vehicle-aware routing, `VehicleProfile`, `suitability_adapter.py`, `RoutingPolicy`, `suitability_assessments.json`.
- `6d58fdf`: Diverse alternative routes, emergency handover intelligence (`handover.py`, `handover_candidates.json`), `accessibility_analysis.py`, `reachability.py`.
- `a44373f` *(verified after fetch)*: Monsoon Reachability Simulator (`backend/app/routing/simulation/{models,engine,accessibility_metrics,network_impact,comparison,export,overrides,rainfall_model,scenario_loader,vulnerability}.py`, `docs/routing/SIMULATOR_API_INTEGRATION.md`) and village-wide accessibility analysis.
- `ae4857a` *(Phase 2D.2 inspection)*: Infrastructure vulnerability analysis (`backend/app/routing/infrastructure/models.py`, `docs/routing/INFRASTRUCTURE_API_GUIDE.md`, `INTEGRATION_REQUIREMENTS.md`). Computes bridges, junctions, segment failure, redundancy, and restoration in memory without persisting speculative infrastructure tables or mutating live closures. **Zero migration blockers.**

**Member 1 Commits Verified in Repository:**
- `e66bbe6`: Interactive Village Road Intelligence map dashboard (`road-intelligence-map.tsx`, `demo-roads.ts`).
- `bc6c75a` *(Phase 2D.2 inspection)*: Citizen Reports (`submit-report-form.tsx`, `mock-reports.ts`), Admin Verification (`verification-workspace.tsx`, `mock-verification.ts`), Analytics (`analytics-dashboard.tsx`, `analytics-helpers.ts`), Emergency Route Planner (`route-planner-panel.tsx`, `demo-routing.ts`), and Monsoon Simulator (`monsoon-simulator-workspace.tsx`, `monsoon-simulator.ts`).

**Member 3 (`origin/yash`) Commits Verified in Repository:**
- `09f6a93` -> `46f9a70` *(Phase 2D.2 inspection)*: Intelligence interfaces & schemas (`backend/app/intelligence/{interfaces,schemas,service}.py`, `docs/intelligence/INTEGRATION.md`). Uses `structured_payload`-compatible Pydantic models, bounded `confidence` (`0..1` or `None`), explicit provenance, and `requires_human_review=True`. **Zero migration blockers.**

---

## 2. Five-Layer Compatibility Matrix

| Domain Concept | Phase 0B Contracts (`contracts/`) | GIS Datasets (`datasets/gis/`) | Member 4 Routing (`backend/app/routing/`) | Member 1 Frontend (`origin/member1/*`) | Phase 2C ORM (`backend/app/models/`) |
|---|---|---|---|---|---|
| **Village** | `V-001`, `state`, `country`, `crs`, `center`, `bounding_box` | `village.json` (`V-001`, `Odisha`, `IN`) | `village_id`, `village_name`, `provenance` | `MOCK_PILOT_VILLAGE` (`pilot-demo-01`); `demo-roads.ts` (`rampur-demo`, `devpur-demo`) | `villages` (`village_code`, `district`, `state`, `country_code`, `center_geom`, `bounding_box`) |
| **User Roles** | `citizen`, `emergency_responder`, `administrator` | N/A | N/A | `UserRole`: `"citizen" \| "emergency" \| "admin"` (**mismatch**) | `profiles.role`: `citizen`, `emergency_responder`, `administrator` |
| **Vehicles** | `ambulance`, `car`, `two_wheeler`, `fire_truck` | `vehicle_profiles.json` (same 4 `vehicle_category` values) | `VehicleCategory` (same 4 values) | `VEHICLE_CATEGORIES`: `"two-wheeler"`, `"truck"`; `RoadVehicleAccess.truck` (**mismatch**) | `VehicleCategory`: `ambulance`, `car`, `two_wheeler`, `fire_truck` |
| **Road Nodes** | `id`, `node_type` (8 types), `is_entry_point`, `is_handover_candidate` | `nodes.geojson` (`N-001`..`N-034`, 8 types) | `interfaces.RoadNode` (`node_id`, 5 literals); `handover_candidates.json` (`HP-001`..`HP-004`) | `RoadNodeProperties` (8 types); `VillageLandmark.kind` | `road_nodes` (`node_code`, 8 `NodeType`s, `is_entry_point`, `is_handover_candidate`, `geom`) |
| **Road Segments** | `id`, `start_node_id`, `end_node_id`, `is_bidirectional`, `width_m` nullable | `roads.geojson` (`R-001`..`R-048`, `surface` 5 types, `road_type` 7 types) | `interfaces.RoadSegment` (`segment_id`, `from_node_id`, `to_node_id`, `bidirectional`) | `RoadSegmentProperties`; `demo-roads.ts` (`lengthKm`, `widthMeters` nullable, `coordinates` `[lng, lat]`) | `road_segments` (`segment_code`, `start_node_id`, `end_node_id`, `is_bidirectional`, `physical_restrictions`, `geom`) |
| **Suitability / Observations** | `suitability`: `passable\|caution\|impassable\|unknown`; `RoadObservation` | `observations.json` (`OBS-001`..`OBS-010`); `suitability_assessments.json` (`status`: `suitable\|caution\|unsuitable`) | `suitability_adapter.py` reads `status` or `passability`; `passable->suitable`, `impassable->unsuitable` | `VehicleAccessStatus`: `passable\|caution\|restricted\|unknown`; `RoadCondition`: `good\|warning\|critical\|unknown` | `road_observations` (separates `source_type`, `condition`, `severity`, `verification_status`, `provenance`, `observed_at`) |
| **Route Outcomes** | `route_found`, `handover_available`, `no_feasible_route`, `insufficient_evidence` | `precomputed_routes.json`, `demo_vehicle_routes.json` | Confirmed mapping + `same_location` edge case (`analyse_village_impact` passes `origin == destination`) | `RouteOverlayItem` (`camelCase`) | `route_history` (`outcome` aligned with Phase 0B + `JSONB` snapshots) |
| **Simulation (`a44373f`)** | `SimulationScenarioType` (4 HTTP values: `normal`, `heavy_rain`, `waterlogging`, `custom_closure`) | `datasets/gis/scenarios/*`, `processed/simulations/*` | `simulation.models.ScenarioType` (9 runtime values) | Simulator UI overlays (`affected_segments_geojson`, `isolated_residential_geojson`, `facility_impact`) | `simulation_history.scenario_type` stores 10-value union + `JSONB` snapshots (`scenario_code` kept separate) |
| **Error Envelope** | `{"error": {"code", "message", "details"}, "meta": ...}` | N/A | `RoutingError.to_dict()` (`400`/`404`/`422`) | `normalizeApiError` reads `detail \|\| message` (**mismatch**) | Backend `ErrorResponse` stays canonical; Member 1 client adapter needed |

---

## 3. Member 4 Confirmations, Schema Gaps & Pending Integration Decisions

1. **Confirmed Member 4 Suitability Adapter Mapping (Phase 7 Backend Adapter Responsibility):**
   - Member 4 confirmed (and [suitability_adapter.py](file:///D:/GaonReach/backend/app/routing/suitability_adapter.py) verified) the canonical-to-GIS value aliases:
     - `passable -> suitable`
     - `caution -> caution`
     - `impassable -> unsuitable`
     - `unknown -> unknown`
   - Because `suitability_adapter.py` reads `item.passability` on `VehicleSuitabilityAssessment` and `item.get("status", item.get("passability", "unknown"))` on runtime mappings, the **Phase 7** backend service adapter must map canonical `suitability -> passability` before invoking `app.routing` *(not implemented in Phase 2C)*.
2. **Confirmed Member 4 Routing Outcome Mappings & `same_location` Pending Decision:**
   - Member 4 confirmed:
     - `route_found` -> `route_found`
     - `no_supported_route` with `insufficient_evidence` -> `insufficient_evidence`
     - `no_supported_route` with other restrictions -> `no_feasible_route`
     - Eligible handover result -> `handover_available`
   - **Pending Decision (`same_location`):** `origin_node_id == destination_node_id` (used e.g. by `MonsoonSimulator.analyse_village_impact` in `a44373f`) produces `same_location` in routing logic. Explicit contract handling in Phase 0B/Phase 7 remains pending (do NOT introduce new contract enum values silently in Phase 2C). Member 4 will supply final runtime Python schemas, sample payloads, and integration documentation before Phase 7 lock-in.
3. **Inspection of `a44373f` (Monsoon Simulator) & `e66bbe6` (Frontend Dashboard) vs. 14 ORM Models:**
   - **Database Scenario Storage Compatibility Resolved (`simulation_history.py`, `enums.py`):**
     - **Public HTTP Vocabulary (`contracts/schemas/common.schema.json`, unchanged):** `normal`, `heavy_rain`, `waterlogging`, `custom_closure` (`4` values).
     - **GIS Runtime Vocabulary (`backend/app/routing/simulation/models.py` @ `a44373f`):** `normal`, `light_rain`, `moderate_rain`, `heavy_rain`, `extreme_rain`, `localized_waterlogging`, `bridge_closure`, `restricted_final_lane`, `custom_closure` (`9` values).
     - **Database Storage Vocabulary (`ck_simulation_history_valid_scenario_type`):** supports the full **10-value union** (`normal`, `light_rain`, `moderate_rain`, `heavy_rain`, `extreme_rain`, `waterlogging`, `localized_waterlogging`, `bridge_closure`, `restricted_final_lane`, `custom_closure`) with `scenario_code` (`SC-001`..) kept separate and `provenance='simulated'` / `is_simulated=true` preserved.
     - **No Lossy Mapping Performed:** `light_rain`/`moderate_rain`/`extreme_rain` are NOT collapsed into `heavy_rain`, `waterlogging` and `localized_waterlogging` are NOT merged, and `bridge_closure`/`restricted_final_lane` are NOT collapsed into `custom_closure`.
     - **Pending Public API Confirmations (not assumed complete):** confirmation on `waterlogging` vs. `localized_waterlogging`, final Member 4 runtime scenario values, future public API scenario expansion (do not assume all 10 stored values are currently submittable through `POST /api/v1/simulations/monsoon`), and `same_location` routing outcome. All remaining simulator outputs (`rainfall_intensity`, `policy`, closures, `facility_impact`, `isolated_clusters`, `compute_accessibility_metrics`) map cleanly into `simulation_history`'s `JSONB` columns.
   - **Member 1 (`e66bbe6` `demo-roads.ts`, `types.ts`, `constants.ts`):** No database schema blocker exists. `road_segments` (`length_m`, nullable `width_m`, `surface`, `geom`), `landmarks`, and `road_observations` support all map panel attributes via Phase 4/7 service serialization. Still pending Member 1 alignment: `UserRole` (`emergency` -> `emergency_responder`, `admin` -> `administrator`), vehicle naming (`two-wheeler` -> `two_wheeler`, `truck` vs. `fire_truck` — NOT assumed semantically equivalent), `pilot-demo-01` vs. `V-001`, and `detail || message` vs. `{error: {code, message, details}, meta}`.
4. **Member 3 (`origin/yash` @ `46f9a70`) Confirmed Suitability & Adapter Decisions:**
   - **Confirmed Suitability Mapping (`app.intelligence` -> Canonical Backend):**
     - `suitable -> passable`
     - `restricted -> caution`
     - `unsuitable -> impassable`
     - `unknown -> unknown`
   - Current generic `TRUCK` `VehicleProfile` represents a larger emergency/service vehicle; a dedicated `fire_truck` configuration will be evaluated during **Phase 6**.
   - Image and audio inputs currently accept local paths; a `bytes + content_type` adapter is planned for **Phase 6** integration.
   - `ai_analyses` accommodates all Member 3 outputs (`structured_payload` JSONB, `confidence` `0..1`, `provenance='ai_inferred'`, `requires_human_verification=true`).
5. **Member 4 Confirmed 9-Scenario Decisions (`ae4857a`):**
   - Preserve previously confirmed 9 final GIS `ScenarioType` values (`normal`, `light_rain`, `moderate_rain`, `heavy_rain`, `extreme_rain`, `localized_waterlogging`, `bridge_closure`, `restricted_final_lane`, `custom_closure`), confirmed GIS scenario mappings (`waterlogging -> localized_waterlogging`, `SC-003` keeps `waterlogging`, `bridge_closure`/`restricted_final_lane -> custom_closure` preserving IDs, `light_rain`/`moderate_rain`/`extreme_rain` kept distinct), and the **10-value database enum** (`simulation_history.scenario_type`).
6. **Member 1 (`origin/member1/frontend` @ `bc6c75a`) Confirmed Product Decisions & Compatibility Triage:**
   - **Confirmed Product Decisions:** MVP supports `fire_truck` (generic relief `truck` excluded); `narrow` represents insufficient physical road width; synthetic scenario severity uses `0–100` (rainfall slider must NOT be labelled `mm/hr`); frontend will consume `5` backend-provided live scenarios when available; two-step report media submission confirmed (`POST /api/v1/reports/media` -> `POST /api/v1/reports`); `needs_info` means additional information is required from the citizen.
   - **Migration-blocking incompatibilities:** **None.** Existing 14 ORM tables support all 7 frontend modules.
   - **Future backend adapter & frontend normalization items:** Distance/ETA unit serialization (`length_m`/`lengthKm`, `estimated_duration_s`/`etaMinutes`), signed media preview URLs (`MediaAttachmentRef`), analytics aggregations, dynamic passability serialization, plus frontend normalization of `UserRole`, `ReportCategory`, `ReportSeverity`, `VerificationStatus`, pilot village IDs, and `ErrorResponse`.
7. **Proposed Future Decisions (Not Yet Implemented — Require New Alembic Revisions Where Schema-Impacting):**
   > **Immutability Rule:** Applied initial migration `20261230_0001` is immutable. All items below are **proposed future changes only** (none implemented yet); any resulting schema changes must use new Alembic revisions.
   - Dedicated `narrow_road` reporting category.
   - `needs_information` report workflow status.
   - `needs_review` verification decision with required reviewer notes.
   - Citizen clarification and resubmission workflow.
   - Media uploader ownership enforcement.
   - Append-only verification audit enforcement.
   - Dedicated least-privilege backend runtime role.
   - `fire_truck` vehicle profile validation.
   - `same_location` routing outcome mapping.
   - Exact synthetic severity preset mappings.

---

## 4. Phase 2D Migration, `auth.users`, PostGIS & RLS Strategy

1. **Pre-Migration Prerequisites & Schema Ownership:**
   - Verify PostGIS is present in Supabase-owned `extensions` schema (`SELECT extname, extnamespace::regnamespace FROM pg_extension WHERE extname = 'postgis';`) before running migrations; never install/modify extensions or create application tables inside `extensions` or `auth`.
   - Application migrations target `public` schema only; Alembic `env.py` `include_object` must ignore `extensions.spatial_ref_sys` and `auth.*`.
   - Run `SET LOCAL search_path TO public, extensions;` inside each migration transaction so unqualified `geometry(POINT|LINESTRING, 4326)` resolves cleanly without altering database-wide `search_path`; migrations require privilege to create tables/indexes only in application schema `public` (and read-only USAGE on `extensions`), never schema-creation rights in untrusted schemas.
2. **Ordered Acyclic Table & Index Creation (14 Local Tables, Zero Circular Local FKs):**
   1. `villages` (+ `idx_villages_center_geom` GiST)
   2. `profiles` (+ `ix_profiles_village_id`, `ix_profiles_role`, plus deferred manual cross-schema FK `ALTER TABLE public.profiles ADD CONSTRAINT fk_profiles_id_auth_users FOREIGN KEY (id) REFERENCES auth.users(id) ON DELETE RESTRICT;` not declared in `Base.metadata`)
   3. `road_nodes` (+ `idx_road_nodes_geom` GiST, `ix_road_nodes_village_node_type`)
   4. `facilities` (+ `idx_facilities_geom` GiST, `ix_facilities_village_category`, `ix_facilities_access_node_id`)
   5. `landmarks` (+ `idx_landmarks_geom` GiST, `ix_landmarks_village_category`, `ix_landmarks_node_id`)
   6. `residential_access_points` (+ `idx_residential_access_points_geom` GiST, `ix_residential_access_points_node_id`)
   7. `road_segments` (+ `idx_road_segments_geom` GiST, `ix_road_segments_start_node_id`, `ix_road_segments_end_node_id`, `ix_road_segments_village_waterlogging`)
   8. `route_history` (+ `ix_route_history_village_created`, `ix_route_history_requester_id`)
   9. `simulation_history` (+ `ix_simulation_history_village_created`, `ix_simulation_history_scenario_code`)
   10. `reports` (+ `idx_reports_gps_geom` GiST, `ix_reports_reporter_created`, `ix_reports_village_workflow`)
   11. `report_media` (+ `ix_report_media_uploader_status`, `ix_report_media_status_expires`)
   12. `road_observations` (+ `ix_road_observations_seg_observed_at`, `ix_road_observations_village_verif`)
   13. `verifications` (+ `ix_verifications_report_verified_at`, `ix_verifications_reviewer_id`)
   14. `ai_analyses` (+ `ix_ai_analyses_report_id`, `ix_ai_analyses_status`)
   - **Rollback ordering:** Drop in exact reverse order (`ai_analyses` -> ... -> `villages`), plus explicit `DROP CONSTRAINT` on `fk_profiles_id_auth_users` before dropping `profiles`.
3. **RLS Requirements (Phase 2D / 3):** Enable Supabase Row-Level Security on `profiles`, `residential_access_points`, `reports`, `report_media`, `ai_analyses`, `verifications`, `route_history`, and `simulation_history` so direct Supabase PostgREST/anon access cannot read private household nodes, reporter PII, or private media storage paths.
4. **Git History Note:** `origin/feature/gis-routing` and `origin/member1/gis-rendering-fix` share no merge base with `main` / `feature/backend`; coordinate rebase or `--allow-unrelated-histories` merge before Phase 2D seeding imports `app.routing.dataset_loader`.
