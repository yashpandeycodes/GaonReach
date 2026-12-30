# GaonReach — Village GIS, Reporting & Private Media Storage APIs (`Phase 4` & `Phase 5`)

> **Implementation Status:** Implemented offline on `feature/backend`; **automated execution and live Supabase database/Storage tests remain deferred per accelerated Phase 4+5 instructions**.
> **Authoritative Contracts:** [contracts/openapi.yaml](file:///D:/GaonReach/contracts/openapi.yaml) (`v0.1.0`)

---

## 1. Implemented Endpoints (`14` Total Operations)

| Phase | Method & Path | `operationId` | Auth / Role Rule |
|---|---|---|---|
| 1 | `GET /api/v1/health` | `getHealth` | Public |
| 3 | `GET /api/v1/users/me` | `getCurrentUser` | Authenticated (`active`/`pending`; `suspended` -> `403`, `Cache-Control: no-store`) |
| 4 | `GET /api/v1/villages` | `listVillages` | Public (paginated `{ items, pagination }`) |
| 4 | `GET /api/v1/villages/{id}` | `getVillage` | Public (`village_id` external code e.g. `V-001`) |
| 4 | `GET /api/v1/villages/{id}/nodes` | `listVillageNodes` | Public; `include_residential=true` on non-synthetic villages requires `emergency_responder` or `administrator` |
| 4 | `GET /api/v1/villages/{id}/roads` | `listVillageRoads` | Public (optional `?condition=` filter; preserves `unknown` and `null` width) |
| 4 | `GET /api/v1/villages/{id}/facilities` | `listVillageFacilities` | Public |
| 4 | `GET /api/v1/villages/{id}/landmarks` | `listVillageLandmarks` | Public (UTF-8 Hindi/local aliases preserved) |
| 4 | `GET /api/v1/villages/{id}/residential-access` | `listVillageResidentialAccess` | `emergency_responder` or `administrator` (`401`/`403`, `Cache-Control: no-store`) |
| 4 | `GET /api/v1/villages/{id}/observations` | `listVillageObservations` | Public sanitized schema (`is_sanitized=true`; preserves `simulated_verified` & `stale`) |
| 5 | `POST /api/v1/reports/media` | `uploadReportMedia` | Authenticated `active` user (`multipart/form-data`: `media_type`, `village_id`, `file`) |
| 5 | `POST /api/v1/reports` | `createReport` | Authenticated `active` user (atomic media attachment & `reporter_id` from JWT) |
| 5 | `GET /api/v1/reports` | `listReports` | Authenticated `active` user (citizens see own reports only; responders/admins see scoped reports) |
| 5 | `GET /api/v1/reports/{id}` | `getReport` | Authenticated `active` owner, `emergency_responder`, or `administrator` (`403` IDOR block) |

---

## 2. Two-Step Media & Report Submission Workflow

1. **Step 1 (`POST /api/v1/reports/media`):**
   - Form fields: `media_type` (`"image"` | `"voice"`), `village_id` (e.g. `"V-001"`), `file` (`UploadFile`).
   - Permitted MIME types (`max 10,485,760 bytes`):
     - Image: `image/jpeg`, `image/png`, `image/webp`
     - Voice: `audio/wav`, `audio/mpeg`, `audio/ogg`, `audio/mp4`, `audio/webm`
   - Server reads incrementally in `64 KiB` chunks (`413 FILE_TOO_LARGE` above `10 MiB`, `400` on empty), verifies magic-byte file headers (`415 UNSUPPORTED_MEDIA_TYPE` on spoofing/mismatch), uploads to private bucket with `x-upsert: false` under server path `temp/<village_code>/<user_id>/<media_id><ext>`, persists `report_media` (`attachment_status="unattached"`, `expires_at` = +`3600s`), reconciles & compensates storage object on DB failure, and returns short-lived `signed_preview_url`.
2. **Step 2 (`POST /api/v1/reports`):**
   - JSON body: `village_id`, `location` (`GeoJSON Point [lon, lat]`), `issue_category`, `description`, `observed_at` (timezone-aware), optional `segment_id`, `landmark_id`, `landmark_text`, `photo_media_id`, `voice_media_id`.
   - Locks referenced `report_media` rows in sorted UUID order (`FOR UPDATE`), verifies ownership (`uploaded_by == current_user.user_id`), matching `village_id`, matching `media_type`, `attachment_status == "unattached"`, `report_id IS NULL`, and `expires_at > now()`, inserts `Report` (`workflow_status="submitted"`, `ai_analysis_status="not_requested"`, `verification_status="community_reported"`), and atomically transitions media to `attached` in a single DB transaction.

---

## 3. Supabase Storage Dashboard Requirements & Environment Variables

Before testing `POST /api/v1/reports/media` live against Supabase:
1. Create private bucket **`road-reports`** in **Supabase Dashboard -> Storage** with **Public bucket OFF**.
2. Populate local `backend/.env`:
   - `SUPABASE_URL=https://<project-ref>.supabase.co`
   - `SUPABASE_PUBLISHABLE_KEY=<publishable-key>`
   - `SUPABASE_SECRET_KEY=<backend-only-secret-key>` *(sent via `apikey` header for private storage calls; never exposed to frontend or logged)*
   - `SUPABASE_STORAGE_BUCKET=road-reports`
   - Optional bounds: `STORAGE_REQUEST_TIMEOUT=10.0`, `MEDIA_MAX_SIZE_BYTES=10485760`, `MEDIA_UPLOAD_TTL_SECONDS=3600`, `MEDIA_SIGNED_URL_TTL_SECONDS=900`.

---

## 4. Pending Contract & Schema Decisions (Deferred Beyond Phase 5)
- `narrow_road` reporting category (`narrow` road width issue) is documented from Member 1 confirmation and deferred to a future contract update + new Alembic revision (unsupported values are NOT inserted or silently coerced).
- `needs_information` workflow status and citizen clarification/resubmission workflow remain deferred to Phase 8 / future revision.
- Runtime live DB verification, live Auth verification, and live Storage upload tests remain **Pending** developer execution.
