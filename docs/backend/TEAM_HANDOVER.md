# GaonReach — Team Handover Documentation (`Phase 0B`)

> **Contract Version:** `0.1.0` | **Phase 8 + 9 Handover Update:** All `24 / 24` OpenAPI operations across `23` paths are implemented on `feature/backend`; teammate `app.intelligence` / `app.routing` / `datasets/gis` branch merge, `requirements.txt` installation, and integration test execution remain with the integration owner.
> **Primary Handover Document:** [BACKEND_API_HANDOVER.md](file:///d:/GaonReach/docs/backend/BACKEND_API_HANDOVER.md).
> **Source of Truth:** [contracts/openapi.yaml](file:///d:/GaonReach/contracts/openapi.yaml), [contracts/schemas/](file:///d:/GaonReach/contracts/schemas/), [VILLAGE_REPORTS_API.md](file:///d:/GaonReach/docs/backend/VILLAGE_REPORTS_API.md), and [AI_ROUTING_INTEGRATION.md](file:///d:/GaonReach/docs/backend/AI_ROUTING_INTEGRATION.md).

---

## Member 1 — Frontend (`Next.js` + `TypeScript`)

- **Status:** Provisional contract prepared (no Member 1 remote branch exists yet; unconfirmed).
- **API Base URL:** `http://localhost:8000/api/v1` (local dev)
- **Endpoint Summary (24 Operations):**
  - System & Auth: `GET /api/v1/health` (Public), `GET /api/v1/users/me` (Authenticated)
  - Villages & MapLibre Data: `GET /api/v1/villages`, `/villages/{id}`, `/villages/{id}/roads`, `/villages/{id}/facilities`, `/villages/{id}/landmarks`, `/villages/{id}/observations` (Public, sanitized); `/villages/{id}/nodes` (Public for road nodes; `include_residential=true` requires `emergency_responder` or `administrator`); `/villages/{id}/residential-access` (`emergency_responder`, `administrator`)
  - Reports & Media: `POST /api/v1/reports/media` (`multipart/form-data`, uploader-bound, magic-byte & 10 MiB validated, no storage path exposed), `POST /api/v1/reports` (atomic `FOR UPDATE` media ownership lock & village FK validation), `GET /api/v1/reports` (role/owner-scoped), `GET /api/v1/reports/{id}` (IDOR-protected, short-lived signed media URLs, `Cache-Control: no-store`), `POST /api/v1/reports/{id}/verify` (active `administrator` only, immutable audit trail) — see [VILLAGE_REPORTS_API.md](file:///d:/GaonReach/docs/backend/VILLAGE_REPORTS_API.md)
  - AI Intelligence: `POST /api/v1/ai/vision`, `POST /api/v1/ai/voice` (Owner, `emergency_responder`, or `administrator`), `POST /api/v1/ai/passability` (`emergency_responder` or `administrator`); adapters ready in [AI_ROUTING_INTEGRATION.md](file:///d:/GaonReach/docs/backend/AI_ROUTING_INTEGRATION.md), returning `503 AI_SERVICE_UNAVAILABLE` until `app.intelligence` is merged
  - Routing & Simulation: `POST /api/v1/routes/calculate`, `POST /api/v1/routes/handover`, `GET /api/v1/simulations/scenarios?village_id=V-001` (unwrap `.scenarios`), `POST /api/v1/simulations/monsoon` (Public for public landmarks/facilities/synthetic demo; non-synthetic residential restricted; returns `503 ROUTING_SERVICE_UNAVAILABLE` until `app.routing` + `datasets/gis/scenarios` are merged)
  - Analytics: `GET /api/v1/villages/{id}/bottlenecks` (Public redacted vs responder/admin full), `GET /api/v1/villages/{id}/analytics` (active `administrator` only) — both require merged `app.routing.infrastructure`; see [BACKEND_API_HANDOVER.md](file:///d:/GaonReach/docs/backend/BACKEND_API_HANDOVER.md)
- **Authentication Flow:** Authenticate via Supabase Auth on frontend using public keys only (`NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY`); attach `Authorization: Bearer <access_token>` in `src/services/api-client.ts`; fetch server-resolved `{ user_id, display_name, role, village_id, status, created_at }` from live `GET /api/v1/users/me` (first authenticated call provisions a default `citizen` profile automatically). See [AUTHENTICATION.md](file:///d:/GaonReach/docs/backend/AUTHENTICATION.md).
- **Request & Response Envelopes:** All JSON responses wrap `data` + `meta` (`request_id`, UTC `timestamp`); errors return `error` (`code`, `message`, `details`) + `meta`.
- **Error Handling:** Distinguish `401 UNAUTHENTICATED` (re-login) from `403 FORBIDDEN` (insufficient role), and handle `POST /api/v1/routes/calculate` HTTP `200` with `status: "no_feasible_route"` / `"handover_available"` gracefully.
- **Mock Example Locations:** [contracts/examples/](file:///d:/GaonReach/contracts/examples/) (`auth/`, `villages/`, `reports/`, `intelligence/`, `routing/`, `simulations/`, `analytics/`, `errors/`).
- **Media Upload Workflow:** Upload image (`JPEG/PNG/WebP`, <= 10 MiB) or audio (`WAV/MP3/OGG/MP4/WebM`, <= 10 MiB) via `POST /api/v1/reports/media`, then pass returned `media_id` to `POST /api/v1/reports`. Backend binds `uploaded_by` from JWT, verifies ownership on report attach (`403` on foreign `media_id`, `409` on replay), hides internal storage paths, and cleans up expired unattached uploads. Never store permanent public URLs for private evidence.
- **MapLibre Integration:** GeoJSON endpoints align structurally at schema level with Member 4's `VillageMap` props; frontend must unwrap `.data` envelopes, map `RouteOverlayItem` (`camelCase`), and map `unreachable_facility_ids` -> `disconnected_facility_ids` (runtime integration untested until Phases 4–9).

---

## Member 3 — AI/ML (`backend/app/intelligence/`)

- **Status:** Provisional contract prepared (no Member 3 remote branch exists yet; unconfirmed).
- **Expected Python Interfaces (in-process, no separate HTTP server):**
  - `analyze_road_image(...)` -> `VisionAnalysisResult`
  - `analyze_voice_report(...)` -> `VoiceAnalysisResult`
  - `estimate_vehicle_passability(...)` -> `VehicleSuitabilityAssessment`
  - `assess_segment_evidence(...)` -> `EvidenceAssessment`
- **Input / Output Schemas:** [vision.schema.json](file:///d:/GaonReach/contracts/schemas/vision.schema.json), [voice.schema.json](file:///d:/GaonReach/contracts/schemas/voice.schema.json), [passability.schema.json](file:///d:/GaonReach/contracts/schemas/passability.schema.json), [evidence.schema.json](file:///d:/GaonReach/contracts/schemas/evidence.schema.json). Full details in [AI_CONTRACT.md](file:///d:/GaonReach/contracts/integration/AI_CONTRACT.md).
- **Allowed Enums:** `RoadCondition`, `SeverityLevel`, `VehicleCategory`, `VehicleSuitability`, `EvidenceFreshness`, `DataProvenance` (`ai_inferred`), `HumanVerificationStatus`.
- **Optional Confidence Handling:** `confidence` is `float | null` in `[0.0, 1.0]`; pass `null` when unavailable—never invent confidence scores or set `requires_human_verification=false`.
- **Exceptions & Dependency Isolation:** Raise structured `IntelligenceError` subclasses (`UnsupportedIntelligenceInputError`, `IntelligenceModelUnavailableError`); Member 2 maps unavailable providers to `503 AI_SERVICE_UNAVAILABLE` while preserving citizen report persistence. Coordinate runtime dependencies before adding to `backend/requirements.txt`.
- **Pending Confirmations:** Confirm Python function signatures, dataclass/Pydantic types, landmark matching inputs, and runtime ML dependencies/env vars.

---

## Member 4 — GIS & Routing (`backend/app/routing/` & `frontend/src/components/maps/`)

- **Status:** Inspected `origin/feature/gis-routing` @ `4ddab18`; backend contracts aligned with `VillageMap` and Phase 1 datasets, **awaiting Member 4 sign-off on adapter vs `interfaces.py` updates**.
- **Accepted Dataset & Identifier Conventions:** Preserves Phase 1 dataset IDs (`V-001`, `N-001`, `R-001`, `F-001`, `L-001`, `H-001`, `OBS-001`, `SC-001`), WGS84 (`EPSG:4326`), `[longitude, latitude]`, metric units, and `is_synthetic` / `provenance: "synthetic"` flags.
- **Field Mapping Responsibilities:** Backend preserves `VillageMap` GeoJSON property keys (`id`, `start_node_id`, `end_node_id`, `is_bidirectional`, `access_node_id`, `local_aliases`, `hindi_aliases`) on HTTP responses, and bridges to `interfaces.RoadNode` / `RoadSegment` (`node_id`, `segment_id`, `from_node_id`, `to_node_id`, `bidirectional`) as documented in [DATA_MAPPING.md](file:///d:/GaonReach/contracts/integration/DATA_MAPPING.md).
- **Vehicle & Scenario Enums:** `ambulance`, `car`, `two_wheeler`, `fire_truck`; `scenario_id` (`SC-001`..`SC-005`) separated from `scenario_type` (`normal`, `heavy_rain`, `waterlogging`, `custom_closure`).
- **Route & Simulation Contracts:** [routing.schema.json](file:///d:/GaonReach/contracts/schemas/routing.schema.json), [handover.schema.json](file:///d:/GaonReach/contracts/schemas/handover.schema.json), [simulation.schema.json](file:///d:/GaonReach/contracts/schemas/simulation.schema.json), [bottleneck.schema.json](file:///d:/GaonReach/contracts/schemas/bottleneck.schema.json).
- **Pending Confirmations:** Confirm README-aligned endpoint paths (`/api/v1/routes/calculate`, `/api/v1/simulations/monsoon`, `/api/v1/villages/{id}/bottlenecks`), `village_id` scoping on `interfaces.py` requests, `node_type` / `VerificationStatus` alignment, and rebasing `feature/gis-routing` onto `main` (disjoint Git histories).
