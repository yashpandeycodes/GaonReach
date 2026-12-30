# GaonReach — Backend Architecture

> **Status Notice (Phase 0A):** This document describes the target modular backend architecture for GaonReach. As of **Phase 0A**, only the directory skeleton, Python 3.13.6 virtual environment, governance rules, environment templates, and documentation are implemented. FastAPI entrypoints, database models, migrations, endpoints, and integrations are **planned** for Phases 1–10 and are explicitly marked as such below.

---

## 1. Project Overview

**GaonReach** (*AI-Powered Rural Last-Mile Reachability and Emergency Route Intelligence*) connects community road-condition reporting, AI-assisted image/voice/passability analysis, and vehicle-aware geospatial routing inside a unified rural accessibility platform.

The MVP focuses on one pilot village (~30–50 road segments) serving three primary user roles:
- **Citizen:** Submits GPS-tagged road condition reports, photographs, and local-language voice observations.
- **Emergency Responder:** Evaluates vehicle-specific reachability, route alternatives, warnings, and handover points.
- **Panchayat Administrator:** Reviews and verifies reports, monitors bottlenecks, and inspects accessibility analytics.

---

## 2. Backend Responsibilities

Member 2 (Backend, Database & Integration Lead) is responsible for:
1. Hosting the single modular **FastAPI** application and all public `/api/v1` REST/GeoJSON endpoints.
2. Enforcing authentication and role-based access control via **Supabase Auth**.
3. Managing **PostgreSQL + PostGIS** persistence, spatial indexing, and **Alembic** migrations.
4. Managing media upload orchestration and signed/public object references via **Supabase Storage**.
5. Coordinating **contract-first** schemas (`contracts/`) across Frontend (Member 1), AI/ML (Member 3), and GIS/Routing (Member 4).
6. Invoking Member 3 (`app.intelligence`) and Member 4 (`app.routing`) modules through clean in-process Python interfaces without running separate AI or routing HTTP services.

---

## 3. Proposed Directory Structure

```text
backend/
├── AGENTS.md                   # [Implemented in 0A] Backend governance & ownership rules
├── .env.example                # [Implemented in 0A] Canonical backend env template
├── requirements.txt            # [Placeholder in 0A] Production dependency manifest
├── requirements-dev.txt        # [Placeholder in 0A] Dev/test dependency manifest
├── Dockerfile                  # [Planned: Phase 10] Container build definition
├── app/
│   ├── __init__.py             # [Implemented in 0A]
│   ├── main.py                 # [Planned: Phase 1] FastAPI app factory & router mount
│   ├── core/                   # [Planned: Phase 1–3] Settings, logging, security, exceptions
│   ├── api/v1/endpoints/       # [Planned: Phase 1–8] Versioned REST HTTP routers
│   ├── database/               # [Planned: Phase 2] Engine, SessionLocal, Base, PostGIS helpers
│   ├── models/                 # [Planned: Phase 2] SQLAlchemy 2.x + GeoAlchemy2 ORM models
│   ├── schemas/                # [Planned: Phase 0B–1] Pydantic v2 API request/response schemas
│   ├── repositories/           # [Planned: Phase 2–8] Data access / spatial query layer
│   ├── services/               # [Planned: Phase 4–8] Domain orchestration & cross-module calls
│   ├── middleware/             # [Planned: Phase 1–3] Request ID, timing, structured error mapping
│   ├── integrations/           # [Planned: Phase 3, 5] Supabase Auth & Storage HTTPX/SDK clients
│   ├── intelligence/           # [Member 3 Exclusive] AI vision, voice, passability modules
│   └── routing/                # [Member 4 Exclusive] GIS dataset loader, graph, routing, simulation
├── migrations/                 # [Canonical location created in 0A; Alembic init planned Phase 2]
└── tests/
    ├── integration/            # [Planned: Phase 1–11] Member 2 API/DB integration tests
    ├── intelligence/           # [Member 3 Exclusive]
    └── routing/                # [Member 4 Exclusive]
```

---

## 4. Modular FastAPI Architecture

GaonReach uses a **modular monolith** pattern in one FastAPI process:

```mermaid
flowchart TB
    Client["Next.js + MapLibre Frontend (Member 1 & 4)"]
    subgraph Backend["Unified FastAPI Backend (Member 2)"]
        MW["Middleware (CORS, Request ID, Error Mapping)"]
        API["API v1 Routers (/api/v1/*)"]
        Auth["Auth & RBAC Dependencies (Supabase JWT)"]
        Svc["Domain Services (Villages, Reports, Routing, Verification, Analytics)"]
        Repo["Repositories (SQLAlchemy 2.x + GeoAlchemy2)"]
        Integ["Integrations (Supabase Auth / Storage)"]
        AI["Member 3: app.intelligence (Python Interface)"]
        GIS["Member 4: app.routing (Python Interface)"]
    end
    DB[("PostgreSQL + PostGIS (Supabase)")]
    Storage[("Supabase Storage Bucket: road-reports")]

    Client -->|HTTPS + Bearer JWT| MW --> API
    API --> Auth
    API --> Svc
    Svc --> Repo --> DB
    Svc --> Integ --> Storage
    Svc --> AI
    Svc --> GIS
```

**Design Rationale (24-Hour Hackathon Practicality):**
- Single deployable backend avoids inter-service network latency, duplicated auth, and distributed deployment overhead.
- Clear internal package separation (`api` -> `services` -> `repositories` -> `models`) keeps Member 2 code testable and prevents business/SQL logic from leaking into HTTP handlers.
- Strict module boundaries allow Member 3 and Member 4 to develop and test independently in `app/intelligence/` and `app/routing/`.

---

## 5. Request Lifecycle

1. **Ingress & Middleware (Planned Phase 1):** Request enters FastAPI via Uvicorn; CORS middleware validates origin against `CORS_ORIGINS`; request-ID and structured logging context attach to the request.
2. **Authentication & Authorization (Planned Phase 3):** Protected routes invoke FastAPI dependencies that validate the Supabase Bearer JWT, resolve `user_id` and application role (`citizen`, `emergency_responder`, `panchayat_admin`), and enforce route permissions.
3. **Schema Validation (Planned Phase 0B/1+):** Pydantic v2 validates path/query/body payloads against ratified `contracts/` schemas.
4. **Service Orchestration (Planned Phase 4–8):**
   - Repositories query PostGIS for road networks, facilities, observations, or reports.
   - Where AI analysis or routing/simulation is required, the service transforms database records into Member 3 / Member 4 Python interface models and invokes them synchronously or in async worker threads (`anyio.to_thread.run_sync` for CPU-bound graph/ML work).
5. **Persistence & Provenance Enforcement (Planned Phase 2–8):** AI outputs are stored with `provenance="ai_inferred"`, community reports with `provenance="observed"`, simulations are never written back to live road segments, and human verification transitions records cleanly.
6. **Serialization & Response:** FastAPI returns standardized JSON/GeoJSON (`EPSG:4326`, `[longitude, latitude]`, metric units, ISO 8601 UTC timestamps).

---

## 6. Proposed Database Architecture

**Status:** Planned (Phase 2). No ORM models or migrations exist yet.

Core logical entities anticipated for PostgreSQL + PostGIS:
- `villages`: Village metadata (`village_id` e.g. `V-001`, name, state, bounding box/centroid geometry, `is_synthetic`).
- `road_nodes`: Topological nodes (`node_id`, `village_id` FK, `geom` `Point(4326)`, `node_type`, `is_entry_point`, `is_handover_candidate`, `provenance`, `verification_status`).
- `road_segments`: Road edges (`segment_id`, `village_id` FK, `from_node_id` FK, `to_node_id` FK, `geom` `LineString(4326)`, `length_m`, `width_m`, `surface`, `road_type`, `condition`, `is_bidirectional`, `is_bridge`, `waterlogging_prone`, `drainage_quality`, `is_closed_confirmed`, `provenance`, `verification_status`, `confidence`, `observed_at`, `updated_at`).
- `facilities`: Essential destinations (`facility_id`, `village_id` FK, `access_node_id` FK, `geom` `Point(4326)`, `category`, `accessibility_metadata`, `provenance`, `verification_status`).
- `landmarks`: Local & multilingual reference points (`landmark_id`, `village_id` FK, `node_id` FK, `geom` `Point(4326)`, `local_aliases`, `hindi_aliases`, `category`).
- `users` / `user_profiles`: Linked to Supabase `auth.users.id`, storing role (`citizen`, `emergency_responder`, `panchayat_admin`) and display metadata.
- `road_reports`: Citizen submissions (reporter ID, optional `village_id`/`segment_id`, GPS `Point(4326)`, text/description, media storage references, `provenance`, `verification_status`, timestamps).
- `ai_assessments`: Structured AI vision/voice/passability outputs linked to reports and/or segments (`provenance="ai_inferred"`, `confidence`, `restriction_codes`, `freshness_status`, `evidence_timestamp`).
- `report_verifications`: Audit trail of Panchayat administrator verification actions (reviewer ID, decision, notes, `verified_at`).

---

## 7. Supabase Authentication

**Status:** Planned (Phase 3).

- Frontend authenticates users directly with Supabase Auth and sends `Authorization: Bearer <access_token>` to FastAPI.
- Backend validates JWT signatures/claims against Supabase project settings (`SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, or JWKS/Auth API via `HTTPX`) without trusting client-supplied role headers.
- Application role (`citizen`, `emergency_responder`, `panchayat_admin`) is resolved server-side from database profile/claims and enforced via FastAPI dependency guards (`require_roles(...)`).
- Public read-only village map/demo endpoints vs authenticated reporting/verification endpoints will be finalized in Phase 0B/Phase 3.

---

## 8. Supabase Storage

**Status:** Planned (Phase 5).

- Bucket name configured via `SUPABASE_STORAGE_BUCKET` (default: `road-reports`).
- Stores citizen-uploaded road photographs and local-language voice recordings.
- Backend uses `SUPABASE_SECRET_KEY` exclusively server-side for privileged storage operations (e.g., issuing signed upload/download URLs or uploading validated media payloads).
- Database records store storage object paths/metadata rather than raw binary blobs.

---

## 9. PostgreSQL and PostGIS

**Status:** Planned (Phase 2).

- **Spatial Reference System:** All geometries stored and served in **WGS84 (`EPSG:4326`)** using `[longitude, latitude]` axis order.
- **Spatial Indexing:** GIST indexes on `geom` columns (`road_nodes`, `road_segments`, `facilities`, `landmarks`, `road_reports`) to support nearest-segment snapping and bounding-box queries.
- **Connection Separation:**
  - `DATABASE_URL` for runtime application queries (supports pooled connections).
  - `MIGRATION_DATABASE_URL` for direct schema DDL execution via **Alembic** in `backend/migrations/`.
- **Seed Strategy:** `database/seed/` will import Member 4's synthetic pilot village (`datasets/gis/`) via `app.routing.dataset_loader` while preserving `source="synthetic"` / `is_synthetic=true` flags.

---

## 10. API Versioning

- All public REST endpoints are mounted under `API_V1_PREFIX=/api/v1` (configured in `backend/.env.example`).
- Breaking contract changes require a coordinated version or contract review under `contracts/`.
- FastAPI auto-generates OpenAPI schema (`/openapi.json`, `/docs`) aligned with ratified `contracts/` specifications.

---

## 11. AI Integration Boundaries (Member 3)

- Member 3 owns `backend/app/intelligence/`.
- Member 2 services invoke Member 3 functions/classes in-process for:
  - Image analysis (`/api/v1/ai/vision` or report enrichment pipeline)
  - Voice transcription & entity extraction (`/api/v1/ai/voice`)
  - Vehicle-specific passability estimation (`/api/v1/ai/passability`)
- **Evidence Boundary:** AI outputs MUST retain `provenance="ai_inferred"` and optional `confidence`. Low-confidence or unverified AI inferences never automatically set `is_closed_confirmed=true`. Missing evidence must remain `unknown` / `null`.

---

## 12. Routing Integration Boundaries (Member 4)

- Member 4 owns `backend/app/routing/`.
- Member 2 services feed PostGIS-backed `RoadNode`, `RoadSegment`, and Member 3 `VehicleSuitabilityAssessment` records into Member 4's `RoutingEngineProtocol` methods:
  - `build_road_graph`, `find_nearest_segment`
  - `calculate_shortest_route`, `calculate_vehicle_route`, `calculate_alternative_routes`
  - `simulate_monsoon`, `find_handover_point`, `analyse_bottlenecks`
- **Simulation Isolation Boundary:** Monsoon simulation outputs (`is_simulated=true`, `provenance="simulated"`) are computed non-destructively and NEVER persisted back onto live `road_segments` rows.
- **No-Route Handling:** Valid `"no_supported_route"` outcomes map to HTTP `200` with `NoSupportedRouteResponse` so the frontend renders actionable handover/closure explanations.

---

## 13. Error Handling Strategy

**Status:** Planned (Phase 1 & Phase 7).

- Uniform structured JSON error envelope across all `/api/v1` endpoints (`error.code`, `error.message`, `error.details`, `request_id`).
- Domain exceptions from `app.routing.exceptions` (`RoutingError` hierarchy) and future `app.intelligence` exceptions are caught in FastAPI exception handlers/middleware and translated cleanly:
  - Validation / invalid coordinate / vehicle / scenario -> `400` or `422`
  - Missing village / segment / report -> `404`
  - Auth / permission errors -> `401` / `403`
  - Unexpected internal failures -> `500` without leaking stack traces or secrets.

---

## 14. Media Upload Strategy

**Status:** Planned (Phase 5).

- Enforce strict file-type allowlists (e.g., JPEG/PNG/WebP images; WAV/MP3/OGG/M4A/WebM audio) and payload size limits at the backend boundary.
- Store media in `road-reports` bucket organized by village/report prefix (e.g., `{village_id}/{report_id}/{filename}`).
- Associate uploaded media metadata (MIME type, size, storage key, upload timestamp) with `road_reports` before triggering asynchronous or on-demand AI processing.

---

## 15. Deployment Overview

**Status:** Planned (Phase 10).

- Containerized via `backend/Dockerfile` running Uvicorn on Python 3.13.6.
- Configured solely via environment variables (`DATABASE_URL`, `SUPABASE_*`, `CORS_ORIGINS`, `LOG_LEVEL`)—no baked secrets.
- Connects to managed Supabase PostgreSQL/PostGIS, Supabase Auth, and Supabase Storage.
- No extra message brokers or orchestration clusters (no Redis/Celery/Kafka/Kubernetes) in the hackathon deployment footprint.

---

## 16. Privacy Considerations

- **No Resident PII in Geospatial Datasets:** Synthetic residential points (`H-001`–`H-012`) represent anonymous access nodes only.
- **Reporter Protection:** Citizen reporter identities and raw contact details must not be exposed publicly on map/dashboard endpoints; public map views expose anonymized road-condition evidence and verification status.
- **Photo/Audio Handling:** Media URLs should be access-controlled or time-limited signed URLs where appropriate, and backend logs must never record raw tokens or personal credentials.

---

## 17. Team Dependencies

| Dependency | Counterpart | Required Synchronization |
|---|---|---|
| Shared API & GeoJSON contracts | Member 1, 3, 4 | Ratify `contracts/` in Phase 0B (resolve GIS naming/endpoint differences) |
| PostGIS schema & seed loader | Member 4 | Align `dataset_loader.py` and `interfaces.py` with DB models |
| AI service Python signatures | Member 3 | Define `app.intelligence` input/output interfaces & env vars in Phase 0B/6 |
| Auth & API client integration | Member 1 | Align `/api/v1` endpoints, CORS, and Supabase JWT flow in Phase 3/9 |

---

## 18. Future Implementation Phases

Execution proceeds strictly one phase at a time as tracked in [PHASE_STATUS.md](file:///d:/GaonReach/docs/backend/PHASE_STATUS.md):
- **Phase 0B:** Shared API and Integration Contracts
- **Phase 1:** FastAPI Application Foundation
- **Phase 2:** Supabase, PostgreSQL and PostGIS
- **Phase 3:** Authentication and Authorization
- **Phase 4:** Village and Geospatial APIs
- **Phase 5:** Reports and Media Management
- **Phase 6:** AI Module Integration
- **Phase 7:** Routing and Simulation Integration
- **Phase 8:** Verification and Analytics
- **Phase 9:** Frontend Integration Support
- **Phase 10:** Deployment
- **Phase 11:** End-to-End Testing
