# GaonReach — Final Backend API & Integration Handover

> **Branch:** `feature/backend` | **Contract Version:** `0.1.0` | **Operations:** `24 / 24` across `23` paths
> **Important Verification Note:** Phases 0–2 (including Alembic migration `20261230_0001` and `123` `V-001` baseline rows) were previously executed and verified live. Runtime execution, automated `pytest` verification for Phases 3–9, cross-branch merge with `origin/main` (`app.intelligence`, `app.routing`, `datasets/gis/scenarios`), and deployment remain **unexecuted / deferred** to the integration owner.

---

## A. Backend Startup Instructions (Windows PowerShell 5.1)

From `D:\GaonReach` (always use `backend/.venv` Python 3.13.6; preserve the custom selector loop for Windows `psycopg` 3 async connections when running without `--reload`):

```powershell
# 1. Install runtime dependencies after merging teammate modules
.\backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt

# 2. Development mode (auto-reload)
.\backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload --port 8000

# 3. Single-process / non-reload mode on Windows (preserves SelectorEventLoop for Psycopg 3)
.\backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --loop app.database.engine:selector_loop_factory --port 8000
```

- **Swagger UI:** `http://127.0.0.1:8000/docs` | **OpenAPI:** `http://127.0.0.1:8000/openapi.json`

---

## B. Complete 24-Operation Endpoint Matrix

| # | Method & Path | Operation ID | Auth | Allowed Roles | Status | External Runtime Dependencies |
|---|---|---|---|---|---|---|
| 1 | `GET /api/v1/health` | `getHealth` | Public | All | Implemented | PostgreSQL (`DATABASE_URL`, optional) |
| 2 | `GET /api/v1/users/me` | `getCurrentUser` | Bearer | Authenticated any | Implemented | Supabase Auth + PostgreSQL |
| 3 | `GET /api/v1/villages` | `listVillages` | Public | All | Implemented | PostgreSQL / PostGIS |
| 4 | `GET /api/v1/villages/{id}` | `getVillage` | Public | All | Implemented | PostgreSQL / PostGIS |
| 5 | `GET /api/v1/villages/{id}/nodes` | `listVillageNodes` | Conditional | Public (road nodes); `responder`/`admin` if `include_residential=true` & non-synthetic | Implemented | PostgreSQL / PostGIS |
| 6 | `GET /api/v1/villages/{id}/roads` | `listVillageRoads` | Public | All | Implemented | PostgreSQL / PostGIS |
| 7 | `GET /api/v1/villages/{id}/facilities` | `listVillageFacilities` | Public | All | Implemented | PostgreSQL / PostGIS |
| 8 | `GET /api/v1/villages/{id}/landmarks` | `listVillageLandmarks` | Public | All | Implemented | PostgreSQL / PostGIS |
| 9 | `GET /api/v1/villages/{id}/residential-access` | `listVillageResidentialAccess` | Bearer | `emergency_responder`, `administrator` | Implemented | Supabase Auth + PostgreSQL / PostGIS |
| 10 | `GET /api/v1/villages/{id}/observations` | `listVillageObservations` | Public | All (sanitized) | Implemented | PostgreSQL |
| 11 | `POST /api/v1/reports/media` | `uploadReportMedia` | Bearer | Active `citizen`, `emergency_responder`, `administrator` | Implemented | `python-multipart`, Supabase Auth & Storage (`road-reports`), PostgreSQL |
| 12 | `POST /api/v1/reports` | `createReport` | Bearer | Active authenticated | Implemented | Supabase Auth + PostgreSQL / PostGIS |
| 13 | `GET /api/v1/reports` | `listReports` | Bearer | Active authenticated (citizen=own, responder/admin=all) | Implemented | Supabase Auth + PostgreSQL + Storage |
| 14 | `GET /api/v1/reports/{id}` | `getReport` | Bearer | Owner, `emergency_responder`, `administrator` | Implemented | Supabase Auth + PostgreSQL + Storage |
| 15 | `POST /api/v1/reports/{id}/verify` | `verifyReport` | Bearer | Active `administrator` only | Implemented | Supabase Auth + PostgreSQL |
| 16 | `POST /api/v1/ai/vision` | `analyzeRoadImage` | Bearer | Owner, `emergency_responder`, `administrator` | Implemented w/ external runtime dep | `app.intelligence` + `GEMINI_API_KEY` + Storage |
| 17 | `POST /api/v1/ai/voice` | `analyzeVoiceReport` | Bearer | Owner, `emergency_responder`, `administrator` | Implemented w/ external runtime dep | `app.intelligence` + `GEMINI_API_KEY` + Storage |
| 18 | `POST /api/v1/ai/passability` | `estimateVehiclePassability` | Bearer | Active `emergency_responder`, `administrator` | Implemented w/ external runtime dep | `app.intelligence` + PostgreSQL |
| 19 | `POST /api/v1/routes/calculate` | `calculateRoute` | Conditional | Public (public destinations); `responder`/`admin` for non-synthetic residential | Implemented w/ external runtime dep | `app.routing` + `networkx`/`shapely`/`pyproj` + PostgreSQL |
| 20 | `POST /api/v1/routes/handover` | `calculateHandoverPoint` | Conditional | Public (public/redacted); `responder`/`admin` for non-synthetic residential | Implemented w/ external runtime dep | `app.routing` + PostgreSQL |
| 21 | `GET /api/v1/simulations/scenarios` | `listSimulationScenarios` | Public | All | Implemented w/ external runtime dep | `datasets/gis/scenarios/` + PostgreSQL |
| 22 | `POST /api/v1/simulations/monsoon` | `runMonsoonSimulation` | Conditional | Public (redacted non-synthetic residential); `responder`/`admin` | Implemented w/ external runtime dep | `app.routing` + `datasets/gis/scenarios/` + PostgreSQL |
| 23 | `GET /api/v1/villages/{id}/bottlenecks` | `getVillageBottlenecks` | Conditional | Public (aggregate/redacted); `responder`/`admin` full nodes | Implemented w/ external runtime dep | `app.routing.infrastructure` + PostgreSQL |
| 24 | `GET /api/v1/villages/{id}/analytics` | `getVillageAnalytics` | Bearer | Active `administrator` only | Implemented w/ external runtime dep | `app.routing.infrastructure` + PostgreSQL |

---

## C. Required Environment Variable Names (Placeholders Only)

From [backend/app/core/config.py](file:///d:/GaonReach/backend/app/core/config.py) and [backend/.env.example](file:///d:/GaonReach/backend/.env.example):

- **Application & HTTP:** `APP_NAME=GaonReach`, `APP_ENV=development`, `DEBUG=false`, `API_V1_PREFIX=/api/v1`, `CORS_ORIGINS=["http://localhost:3000"]`, `LOG_LEVEL=INFO`
- **Database:** `DATABASE_URL=<postgresql+psycopg session pooler with verify-full & prod-ca-2021.crt>`, `MIGRATION_DATABASE_URL=<direct postgresql+psycopg connection>`, `DB_POOL_SIZE=3`, `DB_MAX_OVERFLOW=2`, `DB_POOL_TIMEOUT=10`, `DB_POOL_RECYCLE=900`, `DB_CONNECT_TIMEOUT=10`, `DB_HEALTH_TIMEOUT=5`
- **Supabase Platform:** `SUPABASE_URL=<https://project-ref.supabase.co>`, `SUPABASE_PUBLISHABLE_KEY=<publishable_key>`, `SUPABASE_SECRET_KEY=<secret_key>`, `AUTH_REQUEST_TIMEOUT=5.0`, `AUTH_REQUIRE_CONFIRMED_EMAIL=true`, `AUTH_MAX_TOKEN_LENGTH=8192`
- **Supabase Storage:** `SUPABASE_STORAGE_BUCKET=road-reports`, `STORAGE_REQUEST_TIMEOUT=10.0`, `MEDIA_MAX_SIZE_BYTES=10485760`, `MEDIA_UPLOAD_TTL_SECONDS=3600`, `MEDIA_SIGNED_URL_TTL_SECONDS=900`
- **AI Intelligence:** `GEMINI_API_KEY=<gemini_api_key>`, `GAONREACH_VISION_MODEL=gemini-2.5-flash`, `GAONREACH_VISION_TIMEOUT_SECONDS=30`, `GAONREACH_SPEECH_MODEL=gemini-2.5-flash`, `GAONREACH_SPEECH_TIMEOUT_SECONDS=45`, `FIRE_TRUCK_ALLOW_PROVISIONAL_PROFILE=false`
- **GIS Routing & Scenarios:** `GIS_SCENARIOS_DIR=<optional path, defaults to datasets/gis/scenarios>`

---

## D. Supabase Database & Storage Baseline State

- **Applied Alembic Revision:** `20261230_0001` (immutable initial schema across `14` application tables + `alembic_version`).
- **PostGIS Extension:** PostGIS `3.3.7` installed in `extensions` schema (`EPSG:4326`).
- **Baseline Records Already Imported:** `123` deterministic synthetic GIS baseline rows for **Anandapur Demo Village (`V-001`)** (`1` village, `34` nodes, `48` road segments, `8` facilities, `10` landmarks, `12` residential access points, `10` observations). **Do not reseed.**
- **Private Storage Requirement:** Create private bucket `road-reports` in Supabase Storage (`Public bucket = OFF`).

---

## E. Integration-Owner Responsibilities

1. Merge `feature/backend` with `main` (containing Member 3 `backend/app/intelligence/`, Member 4 `backend/app/routing/`, `datasets/gis/scenarios/`) and Member 1 `origin/member1/frontend`.
2. Install [backend/requirements.txt](file:///d:/GaonReach/backend/requirements.txt) (`python-multipart`, `networkx`, `shapely`, `pyproj`, etc.) into `backend/.venv`.
3. Configure live secrets in `backend/.env` and private `road-reports` bucket; set production `CORS_ORIGINS`.
4. Replace frontend `mock-auth.ts` / `api-client.ts` Bearer placeholder with live Supabase Auth + `GET /api/v1/users/me`, provision trusted `emergency_responder` / `administrator` accounts in `profiles`, and apply remaining frontend DTO fixes listed in §F.
5. Run offline & live `pytest` integration tests, verify OpenAPI parity, and handle deployment (`Phase 10`).

---

## F. Known Limitations & Pending Contract/Frontend Items

- **Frontend (`origin/member1/frontend` @ `da39dab`) incompatibilities:**
  1. `mock-auth.ts` still uses local mock login/signup and `api-client.ts` does not inject a real Supabase `Bearer` JWT or call `GET /api/v1/users/me`.
  2. `verification.service.ts` omits required `is_closed_confirmed: boolean` on `POST /reports/{id}/verify`, and `enums.ts` maps `needs_info -> "disputed"` instead of `"needs_review"` + `reviewer_notes`.
  3. `simulations.service.ts` omits `?village_id=V-001` on `GET /simulations/scenarios` and expects a plain array rather than `{ village_id, scenarios }`.
  4. `villages.service.ts` expects an unpaginated array from `GET /villages` rather than `{ items, pagination }`.
  5. `reports.service.ts` manually sets `"Content-Type": "multipart/form-data"` instead of letting Axios generate the multipart boundary header automatically.
  6. Frontend lacks live client calls for `/ai/vision`, `/ai/voice`, `/ai/passability`, and `/routes/handover`.
- **Same-location routing (`same_location`):** `routing.schema.json` requires non-empty segments (`minItems: 1`) and 2+ nodes (`minItems: 2`); identical-endpoint queries currently return `400 VALIDATION_ERROR` rather than fabricating zero-length geometry.
- **Fire truck profile:** Member 3 lacks a calibrated `fire_truck` profile; defaults to `"unknown"` unless `FIRE_TRUCK_ALLOW_PROVISIONAL_PROFILE=true`.
- **Clarification workflow (`needs_info`):** Represented cleanly via `decision="needs_review"`, `verification_status="pending_review"`, `workflow_status="pending_verification"`, and required `reviewer_notes` without adding unsupported database enums.
- **Database RLS role:** Runtime uses database owner pooler credentials; least-privilege `gaonreach_api_runtime` role remains deferred to hardening.
