# GaonReach — Shared Contracts (`contracts/`)

> **Phase 0A Status:** Preliminary governance and conventions only.
> **Do NOT treat this directory as finalized yet.** Final OpenAPI specifications, JSON Schemas (`contracts/schemas/`), and canonical examples (`contracts/examples/`) belong to **Phase 0B** after cross-team alignment with Members 1, 3, and 4.

---

## 1. Contract Ownership & Change Control

- **Canonical Owner:** Member 2 (Backend, Database & Integration Lead) owns `contracts/`.
- **Change Control:** All changes to public HTTP endpoints, shared payload shapes, enums, identifiers, or cross-module schemas require Member 2 coordination before implementation across frontend, AI, or routing branches.

---

## 2. Preliminary Cross-Team Conventions

1. **API Versioning:** All public HTTP endpoints live under `/api/v1`.
2. **Field Naming:** All JSON keys use `snake_case`.
3. **Timestamps:** Timestamps use timezone-aware **ISO 8601 UTC** (e.g., `2026-12-30T04:30:00Z`).
4. **Measurement Units:** Distances (`length_m`, `distance_m`, `total_distance_m`, `remaining_distance_m`) and road widths (`width_m`) use **metres**.
5. **Coordinate System & Order:** Geographic coordinates use **WGS84 (`EPSG:4326`)**. GeoJSON positions strictly follow **`[longitude, latitude]`** order.
6. **Simulated Data Isolation:** Simulated observations and Monsoon Reachability Simulator outputs MUST be explicitly tagged (`provenance: "simulated"`, `is_simulated: true` / `is_simulation: true`) and never merged into live road state.
7. **Provenance & Verification Distinction:**
   - Community-reported observations (`observed` / `community_reported`) must remain distinguishable from AI inference (`ai_inferred`).
   - Human verification (`verified` / `confirmed`) must remain distinguishable from AI inference (`ai_inferred`) and unverified community reports.
   - Synthetic demonstration records (`synthetic` / `is_synthetic: true`) must remain distinguishable from real field data.
8. **Explicit Unknowns:** Unknown or unmeasured attributes (such as `width_m`, `surface`, `confidence`, or unassessed `condition`) MUST remain `null` or `unknown`—never fabricate defaults or treat missing measurements as verified safe.
9. **Security & Permissions:** Authentication (Supabase JWT) and role-based authorization (`citizen`, `emergency_responder`, `panchayat_admin`) are enforced server-side by the FastAPI backend.

---

## 3. Preliminary Conflicts Flagged for Phase 0B Resolution

Based on the Phase 0A read-only audit of `origin/feature/gis-routing` (detailed in [GIS_INTEGRATION_AUDIT.md](file:///d:/GaonReach/docs/backend/GIS_INTEGRATION_AUDIT.md)), the following items conflict with or diverge from these preliminary conventions and must be resolved before finalizing Phase 0B schemas:

1. **Endpoint Path Divergence:** Root `README.md` (`/api/v1/villages/{id}/roads`, `/api/v1/routes/calculate`, `/api/v1/simulations/monsoon`, `/api/v1/villages/{id}/bottlenecks`) vs. `docs/routing/INTEGRATION_REQUIREMENTS.md` (`/api/v1/gis/network`, `/api/v1/routing/calculate`, `/api/v1/routing/simulate`, `/api/v1/routing/bottlenecks`, `/api/v1/routing/handover`).
2. **Identifier Format Divergence:** `docs/routing/DATA_CONTRACT_PROPOSAL.md` (`node_001`, `seg_001`) vs. actual Phase 1 synthetic datasets (`V-001`, `N-001`, `R-001`, `F-001`, `L-001`, `H-001`, `OBS-001`, `SC-001`).
3. **Dataset GeoJSON Keys vs. `interfaces.py` (`extra="forbid"`):** `roads.geojson` (`id`, `start_node_id`, `end_node_id`, `is_bidirectional`) vs. `interfaces.RoadSegment` (`segment_id`, `from_node_id`, `to_node_id`, `bidirectional`), plus `node_type` and `verification_state` enum mismatches.
4. **Timestamp Offset:** GIS synthetic datasets currently use `+05:30` (`2026-12-30T10:00:00+05:30`) rather than UTC (`Z`). In Phase 0B we will confirm accepting timezone-aware inputs while standardizing API output serialization in UTC.
5. **Pending Member 3 AI Schemas:** Member 3 (`backend/app/intelligence/`) has not yet published AI vision, voice, and passability request/response proposals on `feature/backend`.
