# GaonReach — Member 4 Persistent Development Context

> **Read this file before starting every future Member 4 development phase.**

## 1. Project Description & Hackathon Objective

**Project Name:** GaonReach  
**Full Title:** AI-Powered Rural Last-Mile Reachability and Emergency Route Intelligence  
**Repository:** `https://github.com/yashpandeycodes/GaonReach.git`  
**Context:** 24-hour national-level hackathon, 4 developers working simultaneously on separate Git branches.

GaonReach is a community-driven rural geospatial platform that determines whether a specific vehicle can reach a specific destination using available road-condition evidence.

Our flagship feature is the **Monsoon Reachability Simulator**, demonstrating how changing road conditions affect vehicle accessibility, route selection, emergency handover points, and infrastructure bottlenecks within a pilot village.

## 2. Member 4 Responsibilities (Exclusive Ownership)

- Interactive MapLibre GL JS maps and GIS UI components
- Geospatial data processing and GeoJSON handling
- Pilot village road datasets (clearly labelled synthetic/OSM-derived)
- Road network construction and validation
- Graph algorithms (Dijkstra routing, A* routing where useful)
- Vehicle-aware route computation
- Alternative route generation
- Route geometry generation
- Road snapping and nearest-segment detection
- Monsoon Reachability Simulator (non-destructive scenario overlays)
- Scenario-based road closures
- Emergency handover point identification
- Infrastructure bottleneck detection
- Connected-component analysis
- Road network vulnerability analysis
- Map layers, markers, legends, and route visualisation

## 3. Other Team Members' Responsibilities (Do Not Duplicate)

- **Member 1 — Frontend & UI/UX:** Next.js configuration, landing page, auth UI, citizen/emergency/panchayat dashboards, navigation, app-wide styling, state management, API client, `frontend/package.json` and lockfiles.
- **Member 2 — Backend & Database:** FastAPI app (`backend/app/main.py`), public API endpoints, auth, Supabase, PostgreSQL/PostGIS, DB models & migrations, media storage, shared contracts, `backend/requirements.txt`, deployment config, root config (`.gitignore`, `README.md`).
- **Member 3 — AI/ML Engine:** Road image analysis, computer vision, speech recognition, voice information extraction, road-condition classification, vehicle passability assessment, evidence freshness and confidence, AI evaluation.

## 4. Strict File Ownership Boundaries

### Permitted Directories (Member 4)
- `frontend/src/components/maps/`
- `frontend/src/gis/` (`types/`, `utils/`, `constants/`, `layers/`, `hooks/`)
- `backend/app/routing/`
- `backend/tests/routing/`
- `datasets/gis/` (`raw/`, `processed/`, `synthetic/`, `scenarios/`)
- `docs/routing/`

### Forbidden Directories & Files (Never Modify Directly)
- `frontend/package.json` and frontend lockfiles
- `frontend/src/app/`, `frontend/src/components/ui/`, `admin/`, `citizen/`, `emergency/`
- `frontend/src/services/`, `frontend/src/store/`
- `backend/app/main.py`, `api/`, `core/`, `database/`, `models/`, `schemas/`, `intelligence/`
- `backend/requirements.txt`, database migrations, shared `contracts/`
- Root `README.md`, root `.gitignore`, root environment configuration (`.env*`)

If integration requires changing a forbidden file, document the exact required change in `docs/routing/INTEGRATION_REQUIREMENTS.md`.

## 5. Git Branch & Safety Rules

- **Shared feature branch:** `feature/gis-routing`. Phase 7 validation is isolated in `feature/gis-routing-phase7`, based on `origin/feature/gis-routing`; the original development worktree remains untouched.
- Always verify active branch before editing, committing, or pushing.
- **Never** commit or push to `main` or `develop`.
- **Never** merge into `main`, force push, delete other members' branches, run destructive resets, or run `git clean -fd`.
- **Never** stage `.env`, credentials, tokens, virtual environments, or `__pycache__`/pytest caches.
- **Never** use unrestricted `git add .`; stage only explicit Member 4 paths.
- **Note on Phase 0 repo state:** `origin` was empty when cloned. `feature/gis-routing` was initialized as an orphan branch for the first Member 4 commit. When Member 2 publishes the shared initial commit on `main`/`develop`, Member 4 must rebase/align cleanly while preserving all Member 4 changes.

## 6. Agreed Technology Stack

- **Frontend:** Next.js, React, TypeScript, Tailwind CSS, MapLibre GL JS, GeoJSON, Lucide React
- **Backend:** Python 3.11+ (local dev environment currently Python 3.13.7), FastAPI (Member 2), NetworkX, Pydantic v2, Shapely, PyProj
- **Database:** PostgreSQL + PostGIS (Supabase, managed by Member 2)
- **Geospatial Data:** OpenStreetMap where appropriate, GeoJSON, clearly labelled synthetic demonstration data
- **Testing:** Pytest (backend routing), frontend test runner configured by Member 1

No separate FastAPI app or nested Next.js app may be created.

## 7. Architecture Decisions

- **Strict Compute/Render Separation:** All graph construction, shortest-path, vehicle-aware routing, simulation, handover, and bottleneck computations live in `backend/app/routing/` (Python). The frontend (`frontend/src/gis/`, `frontend/src/components/maps/`) handles only GeoJSON transformation, interactive controls, and MapLibre rendering.
- **Isolated Local Dev Venv:** Because root `.gitignore` does not exist yet, Member 4's Python virtual environment is kept **outside** the repository at `C:\volume d\hackethon\Gao\.venv-routing`.
- **Non-Destructive Simulations:** Scenario simulations apply overlays to a copy/view of the base graph and never mutate live or verified road network state.
- **Proposed Contracts First:** `backend/app/routing/constants.py`, `backend/app/routing/interfaces.py`, and `docs/routing/DATA_CONTRACT_PROPOSAL.md` use proposed lowercase machine-readable identifiers until Member 2 and Member 3 publish official shared contracts.

## 8. Data & Geospatial Conventions

- GeoJSON geometry coordinates strictly follow **`[longitude, latitude]`** in **WGS84 (`EPSG:4326`)**.
- Distance and road width are measured in **metres** (`length_m`, `width_m`, `distance_m`).
- Timestamps use **ISO 8601 with explicit timezone offset** (e.g., `2026-12-30T10:30:00+05:30` or `Z`).
- Road node and segment IDs are **stable strings** (e.g., `node_001`, `seg_001`).
- Proposed vehicle IDs: `ambulance`, `car`, `two_wheeler`, `fire_truck`.
- Proposed scenario IDs: `normal`, `heavy_rain`, `waterlogging`, `custom_closure`.
- Proposed road conditions: `normal`, `potholes`, `damaged`, `muddy`, `waterlogging`, `obstruction`, `unknown`.

## 9. Safety & Uncertainty Requirements

- **Provenance transparency:** Every record distinguishes `observed`, `simulated`, `ai_inferred`, `verified`, `synthetic`, and `unknown`.
- **Missing != Verified:** Absent width, condition, or confidence values remain `null` or `unknown` and must never be silently treated as verified or safe.
- **Confirmed closures != Uncertain observations:** Only `is_closed_confirmed: true` represents a confirmed closure; uncertain or stale reports produce caution/uncertainty flags rather than false certainty.
- **No arbitrary thresholds:** Do not hardcode unsupported vehicle dimension limits or unverified safety cutoffs.
- **Honest failures:** Return `NoSupportedRouteResponse` when no supported route exists; never fabricate a valid route or fake success payload.
- **Simulation isolation:** All simulation results must carry `is_simulated: true` / `provenance: "simulated"` and remain visually and logically separate from live road evidence.

## 10. Integration Expectations

- Member 1 embeds Member 4's MapLibre components inside Next.js pages and installs `maplibre-gl` + `@types/geojson` (+ selected `@turf/*` modules if needed).
- Member 2 mounts FastAPI endpoints that import `backend/app/routing/` and persists/serves road segments, nodes, facilities, and observations in PostGIS.
- Member 3 feeds `VehicleSuitabilityAssessment` records (passability, restriction codes, freshness, confidence, explanation) into the routing engine.
- Exact requests are tracked in `docs/routing/INTEGRATION_REQUIREMENTS.md`.

## 11. Development Roadmap

| Phase | Title | Status |
|---|---|---|
| Phase 0 | Repository setup and branch isolation | Completed |
| Phase 1 | Village dataset and geospatial foundation | Completed |
| Phase 2 | Interactive MapLibre map | Completed |
| Phase 3 | Graph construction and shortest path | Completed |
| Phase 4 | Vehicle-aware intelligent routing | Completed |
| Phase 5 | Alternative routing and handover points | Completed |
| Phase 6 | Monsoon Reachability Simulator | Completed |
| Phase 7 | Infrastructure bottleneck intelligence | Completed |
| Phase 8 | Advanced map visualisation | Pending |
| Phase 9 | Backend and AI integration | Pending |
| Phase 10 | Testing and optimisation | Pending |
| Phase 11 | Final integration and demonstration | Pending |

## 12. Current Implementation Status

- Cloned empty repository `https://github.com/yashpandeycodes/GaonReach.git` and created orphan branch `feature/gis-routing`.
- Scaffolded owned directories across `frontend/`, `backend/`, `datasets/gis/`, and `docs/routing/`.
- Created routing package foundations (`__init__.py`, `constants.py`, `exceptions.py`, `interfaces.py`, `requirements-routing.txt`).
- Created architecture, data contract proposal, integration requirements, progress tracker, and this context file.
- Implemented Phases 1–7, including the Phase 7 non-destructive infrastructure failure/restoration engine, tests, exports, benchmark, and Member 1/2 integration guides.
- Phase 7 detailed results and measured limits are recorded in `docs/routing/PHASE7_RESULTS.md`.
- The Phase 7 validation worktree is based on `origin/feature/gis-routing`; the original local feature branch was preserved.
- Remaining work includes Member 1 map visualization, Member 2 API wiring, and later roadmap phases.
