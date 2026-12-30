# GaonReach — Frontend Integration Contract (Member 1)

> **Contract Version:** `0.1.0` (Provisional — Member 1 has no visible remote branch yet; awaiting Member 1 review)
> **Primary OpenAPI Spec:** [openapi.yaml](file:///d:/GaonReach/contracts/openapi.yaml)

---

## 1. Base URL & Transport

- **Local Development Base URL:** `http://localhost:8000`
- **Versioned API Prefix:** `/api/v1`
- **Content Types:** `application/json` for all JSON/GeoJSON requests and responses; `multipart/form-data` exclusively for `POST /api/v1/reports/media`.
- **Standard Envelope:**
  - Success: `{ "data": <typed payload>, "meta": { "request_id": "...", "timestamp": "...Z" } }`
  - Error: `{ "error": { "code": "...", "message": "...", "details": [...] }, "meta": { ... } }`

---

## 2. Authentication & Role Model (Supabase Auth)

- Member 1 integrates Supabase Auth client-side using public environment keys (`NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` / anon key).
- **Never** place `SUPABASE_SECRET_KEY`, `DATABASE_URL`, or `MIGRATION_DATABASE_URL` in frontend code or `NEXT_PUBLIC_*` variables.
- Attach `Authorization: Bearer <access_token>` on authenticated API requests.
- Call `GET /api/v1/users/me` after login to obtain server-resolved `user_id`, `role` (`citizen`, `emergency_responder`, `administrator`), `village_id`, and `status`.
- **401 vs. 403 Handling:**
  - `401 UNAUTHENTICATED`: prompt re-authentication / sign-in.
  - `403 FORBIDDEN`: show permission notice (do not pretend a citizen has administrator or responder privileges).

---

## 3. Role-Restricted Data, Residential Privacy & Sanitization

- `GET /api/v1/villages/{id}/residential-access` is restricted to `emergency_responder` and `administrator` (`401`/`403`).
- `GET /api/v1/villages/{id}/nodes` omits `node_type="residential_access"` on non-synthetic villages for public callers; `include_residential=true` requires `emergency_responder` or `administrator` (`401`/`403`).
- `POST /api/v1/routes/calculate`, `POST /api/v1/routes/handover`, `POST /api/v1/simulations/monsoon`, and `GET /api/v1/villages/{id}/bottlenecks` allow public queries only for public landmarks, facilities, public road nodes, and explicitly synthetic demo destinations (`is_synthetic=true`); non-synthetic residential routing or unredacted residential impact requires `emergency_responder` or `administrator` (`401`/`403`).
- `GET /api/v1/villages/{id}/observations` returns sanitized public observation summaries (`is_sanitized: true`) without reporter PII, private media paths, household coordinates, or raw voice transcripts.
- `POST /api/v1/reports/{id}/verify` and `GET /api/v1/villages/{id}/analytics` are restricted to `administrator`.
- `GET /api/v1/reports` and `GET /api/v1/reports/{id}` scope sensitive reporter details and short-lived signed media URLs (`signed_url` + `signed_url_expires_at`) by role/ownership. Never cache signed media URLs permanently.

---

## 4. MapLibre `VillageMap` Compatibility & Frontend Normalization

> **Compatibility Status:** **Schema-level compatibility** and **documented adapter mappings** have been verified statically against `origin/feature/gis-routing` (`4ddab18`). **Actual runtime integration has NOT been tested yet** because FastAPI endpoints belong to Phases 1–7.

Before passing backend API responses into Member 4's `VillageMap` and `normalizeVillageNetwork()`, Member 1's API client must perform the following envelope unwrapping and property normalization:
- **Envelope Unwrapping:** All JSON endpoints wrap payloads in `{ "data": ..., "meta": ... }`; unwrap `.data` before passing to GIS utilities.
- **Village & Collections:** `GET /api/v1/villages/{id}` -> `resp.data` (`VillageMetadata`); `/nodes` -> `resp.data.nodes`; `/roads` -> `resp.data.roads` + `resp.data.critical_segment_ids` (`criticalSegmentIds`); `/facilities` -> `resp.data.facilities`; `/landmarks` -> `resp.data.landmarks`; `/observations` -> `resp.data.observations`.
- **Residential Access:** Privileged roles pass `resp.data.residential_access` from `/residential-access`; unauthenticated/citizen views supply an empty `FeatureCollection` (`{ type: "FeatureCollection", features: [] }`).
- **Route Overlay Normalization (`snake_case` -> `camelCase`):** Map `resp.data.recommended_route` and `resp.data.alternatives[]` fields from `POST /api/v1/routes/calculate` into `RouteOverlayItem`: `route_id` -> `id`, `segment_ids` -> `segmentIds`, `total_distance_m` -> `totalDistanceM`, `resp.data.is_simulated` -> `isSimulated`, and `uncertainty_flags` -> `uncertaintyFlags`.
- **Simulation Overlay Normalization:** Map `POST /api/v1/simulations/monsoon` `resp.data.unreachable_facility_ids` -> `ScenarioOverlayConfig.disconnected_facility_ids` alongside `affected_segments` and `disconnected_node_ids`.

---

## 5. Media Upload, Ownership & Citizen Reporting Flow

1. Upload photo (`image/jpeg|png|webp`, max `10 MiB`) or voice (`audio/wav|mpeg|ogg|mp4|webm`, max `10 MiB`) via `POST /api/v1/reports/media` (`multipart/form-data`).
2. Server binds `uploaded_by` from the Supabase Bearer JWT, stores the object privately without exposing internal storage bucket/object paths, sets `ownership_scope="uploader_only"`, `attachment_status="unattached"`, and `expires_at` (temporary upload TTL), and returns `media_id` plus a short-lived `signed_preview_url`.
3. Submit report metadata via `POST /api/v1/reports` (`application/json`) referencing `photo_media_id` and/or `voice_media_id`.
4. **Ownership & Replay Enforcement:** Backend verifies each supplied `media_id` belongs to the authenticated uploader (or an explicitly authorized admin workflow), matches `media_type` and `village_id`, and is `"unattached"` (`403 FORBIDDEN` on foreign media, `409 CONFLICT` on replay/mismatch). Unattached uploads past `expires_at` are removed by scheduled orphaned-upload cleanup.
5. Reports persist even if downstream AI analysis fails (`ai_analysis_status: "failed" | "unavailable"`).
