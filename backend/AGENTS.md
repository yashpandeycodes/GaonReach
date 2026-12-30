# GaonReach — Backend Development Rules (`backend/AGENTS.md`)

> **Read this file before making any changes inside `backend/`, `contracts/`, `database/`, or `docs/backend/`.**

---

## 1. Project Context

**Project:** GaonReach — *AI-Powered Rural Last-Mile Reachability and Emergency Route Intelligence*
**Context:** 24-hour hackathon with four developers collaborating concurrently across dedicated Git branches.

GaonReach is a community-driven rural geospatial intelligence platform that determines whether specific vehicles (such as ambulances, cars, two-wheelers, or fire trucks) can reach destinations within villages under changing road conditions.

**Core Capabilities:**
- Citizen road-condition reporting (GPS capture, road photographs, local-language voice reports)
- AI-assisted road-condition detection and vehicle-specific passability estimation (Member 3)
- Human verification and Panchayat administration
- Interactive village maps, emergency vehicle routing, alternative routes, Monsoon Reachability Simulator, accessible handover points, and infrastructure bottleneck identification (Member 4 + Member 1)
- Unified FastAPI backend, PostgreSQL/PostGIS persistence, Supabase Auth/Storage, and cross-team integration contracts (Member 2)

**Primary User Roles:**
1. `citizen`
2. `emergency_responder`
3. `panchayat_admin`

**Initial MVP Scope:** One pilot village targeting approximately 30–50 road segments.

---

## 2. Member 2 Responsibilities (Backend, Database & Integration Lead)

Member 2 owns:
- FastAPI application lifecycle (`backend/app/main.py`) and all public `/api/v1` HTTP endpoints
- Core configuration, logging, security, and error handling (`backend/app/core/`, `backend/app/middleware/`)
- SQLAlchemy 2.x + GeoAlchemy2 + PostGIS models, repositories, and database sessions (`backend/app/database/`, `backend/app/models/`, `backend/app/repositories/`)
- Canonical Alembic database migrations (`backend/migrations/`) and seed scripts (`database/seed/`)
- Business orchestration services (`backend/app/services/`) integrating Member 3 (`app.intelligence`) and Member 4 (`app.routing`) via Python interfaces
- External service clients (`backend/app/integrations/` — Supabase Auth, Supabase Storage)
- Shared API & data contracts (`contracts/`)
- Backend dependency manifests (`backend/requirements.txt`, `backend/requirements-dev.txt`), container configuration (`backend/Dockerfile`), and environment templates (`.env.example`, `backend/.env.example`)
- Integration tests (`backend/tests/integration/`) and backend documentation (`docs/backend/`)

---

## 3. Strict Ownership Boundaries

### Member 2 Owned Paths (Permitted)
- `backend/app/main.py`
- `backend/app/core/`
- `backend/app/api/`
- `backend/app/database/`
- `backend/app/models/`
- `backend/app/schemas/`
- `backend/app/repositories/`
- `backend/app/services/`
- `backend/app/middleware/`
- `backend/app/integrations/`
- `backend/migrations/`
- `backend/tests/integration/`
- `backend/requirements.txt`
- `backend/requirements-dev.txt`
- `backend/Dockerfile`
- `backend/.env.example`
- `backend/AGENTS.md`
- `contracts/`
- `database/`
- `docs/backend/`
- `.gitignore`
- `.env.example`

### Protected Directories — DO NOT MODIFY

#### Member 3 — AI/ML (Protected)
- `backend/app/intelligence/`
- `backend/tests/intelligence/`
- `datasets/ai/`
- `docs/intelligence/`

#### Member 4 — GIS & Routing (Protected)
- `frontend/src/components/maps/`
- `frontend/src/gis/`
- `backend/app/routing/`
- `backend/tests/routing/`
- `datasets/gis/`
- `docs/routing/`

#### Member 1 — Frontend (Protected)
- `frontend/` (except GIS-owned directories above)
- `frontend/package.json` and frontend lockfiles
- `docs/frontend/`

**Mandatory Rule:** Instructions and edits MUST strictly respect the ownership of `backend/app/intelligence/` (Member 3) and `backend/app/routing/` (Member 4). Never modify another member's files, never create placeholder files inside another member's directories, and never implement AI inference algorithms or graph-routing algorithms inside Member 2 services.

---

## 4. Approved Technology Stack & Architectural Constraints

- **Runtime:** Python 3.13.6
- **API Framework:** FastAPI + Uvicorn + Pydantic v2 + Pydantic Settings + OpenAPI
- **Persistence:** PostgreSQL + PostGIS + SQLAlchemy 2.x + GeoAlchemy2 + Alembic
- **Platform Services:** Supabase Authentication, Supabase Storage, Supabase PostgreSQL
- **HTTP Client & Testing:** HTTPX, Pytest
- **Packaging:** Docker

**Architecture Constraints:**
- Maintain **one modular FastAPI backend**.
- Member 2 owns **all public HTTP endpoints**.
- Member 3's intelligence module and Member 4's routing module operate through agreed Python interfaces imported by Member 2 services/endpoints.
- **Do not** introduce independent AI or routing HTTP servers.
- **Do not** introduce Redis, Celery, Kafka, Kubernetes, or extra infrastructure unless explicitly approved in a later phase.

---

## 5. Python 3.13 Virtual Environment & PowerShell 5.1 Rules

- **Operating System / Shell:** Windows 11 / Windows PowerShell 5.1.
- **PowerShell Syntax:** Do NOT use `&&` or `||` for command chaining; use `;` and check `$LASTEXITCODE`.
- **Mandatory Python Version:** Python **3.13.6** via `backend/.venv/`.
  - Do NOT use the default Python 3.15 interpreter.
  - Do NOT install application packages globally.
  - Do NOT uninstall or modify system Python installations or global PowerShell execution policies.
- **Explicit Interpreter Usage (preferred):**
  ```powershell
  .\backend\.venv\Scripts\python.exe --version
  .\backend\.venv\Scripts\python.exe -m pip --version
  .\backend\.venv\Scripts\python.exe -m pytest backend\tests\integration
  ```
  *(Note: If `py -3.13` is unavailable on a developer workstation where Python 3.13.6 is installed per-user, invoke `.\backend\.venv\Scripts\python.exe` directly or the Python 3.13.6 executable path used to create `backend/.venv/`.)*

---

## 6. Engineering, Security & Governance Rules

1. **Contract-First Development:** Define and ratify shared JSON/OpenAPI/Pydantic conventions under `contracts/` (Phase 0B) before wiring endpoints, AI outputs, or routing inputs. Changes to shared contracts require Member 2 coordination.
2. **Dependency Ownership:** Only Member 2 updates `backend/requirements.txt` and `backend/requirements-dev.txt`. Coordinate with Member 3 and Member 4 when merging module dependencies (e.g., `backend/app/routing/requirements-routing.txt`).
3. **Authentication & Authorization:** Backend enforces Supabase JWT verification, user identity resolution, and role-based access control (`citizen`, `emergency_responder`, `panchayat_admin`) across protected endpoints.
4. **Database Migration Ownership:** `backend/migrations/` is the single canonical Alembic migration history. Never create duplicate migration histories.
5. **No Fabricated Data:** Never fabricate API results, performance metrics, geographical observations, AI confidence scores, or verification statuses. Preserve explicit provenance (`observed`, `simulated`, `ai_inferred`, `verified`, `synthetic`, `unknown`) and keep unknown measurements as `null` / `unknown`.
6. **No Hardcoded Secrets:** Never commit `.env`, API keys, service-role secrets, JWTs, or database passwords. Only `.env.example` and `backend/.env.example` are committed. Never expose `SUPABASE_SECRET_KEY`, `DATABASE_URL`, or `MIGRATION_DATABASE_URL` to frontend variables.
7. **Git Safety:** Never execute destructive Git commands (`reset --hard`, `clean -fd`, `push --force`), never switch/merge/rebase branches automatically, and never automatically stage, commit, or push changes.
8. **Testing & Validation:** Report only tests and commands actually executed after the final edit. State exact scope and failures honestly.
9. **One Phase at a Time:** Execute only the active approved phase. Report phase completion status in `docs/backend/PHASE_STATUS.md` and stop at the end of the phase for review before proceeding.
