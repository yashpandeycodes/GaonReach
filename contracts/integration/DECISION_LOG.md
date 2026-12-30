# GaonReach — Cross-Team Contract Decision Log (`DECISION_LOG.md`)

---

## 1. Resolution of the Five Phase 0A GIS Discrepancies

| # | Phase 0A Discrepancy | Phase 0B Resolution (`0.1.0`) | Status |
|---|---|---|---|
| 1 | **Endpoint Path Divergence** (`README.md` `/villages/{id}/roads`, `/routes/calculate`, `/simulations/monsoon` vs `INTEGRATION_REQUIREMENTS.md` `/gis/network`, `/routing/calculate`, `/routing/simulate`) | Standardized on root `README.md` paths (`/api/v1/villages/{id}/roads`, `/api/v1/routes/calculate`, `/api/v1/simulations/monsoon`, `/api/v1/villages/{id}/bottlenecks`), adding 6 justified endpoints (`/nodes`, `/residential-access`, `/observations`, `/reports/media`, `/routes/handover`, `/simulations/scenarios`) with zero redundant aliases. | Proposed by M2; pending M4 & M1 sign-off |
| 2 | **Identifier Format Mismatch** (`DATA_CONTRACT_PROPOSAL.md` `node_001`/`seg_001` vs Phase 1 dataset `V-001`/`N-001`/`R-001`/`F-001`/`L-001`/`H-001`/`OBS-001`/`SC-001`) | Standardized on actual Phase 1 GIS dataset IDs (`V-xxx`, `N-xxx`, `R-xxx`, `F-xxx`, `L-xxx`, `H-xxx`, `OBS-xxx`, `SC-xxx`) across APIs and PostGIS; UUIDs reserved for users, reports, media, AI analyses, and verifications. | Proposed by M2; aligned with M4 datasets |
| 3 | **GeoJSON Property Keys vs `interfaces.py` (`extra="forbid"`)** | Preserved Member 4 MapLibre `VillageMap` property names (`id`, `start_node_id`, `end_node_id`, `is_bidirectional`, `access_node_id`, `local_aliases`, `hindi_aliases`) in public GeoJSON API responses; documented backend adapter mapping to `interfaces.RoadNode`/`RoadSegment` (`node_id`, `segment_id`, `from_node_id`, `to_node_id`, `bidirectional`). | Proposed by M2; pending M4 confirmation on adapter vs widening `interfaces.py` |
| 4 | **Timestamp Offset (`+05:30` vs UTC)** | Accept any timezone-aware ISO 8601 timestamp (`Z` or `+HH:MM`) on inputs and dataset import; serialize all backend API responses in UTC (`Z`). Reject timezone-less timestamps. | Confirmed convention in `0.1.0` |
| 5 | **Observation & Scenario Schema Differences** (`stale` in `verification_state`, `affected_segments` objects vs `affected_segment_ids`, `scenario_id` vs `scenario_type`) | Separated `verification_status` from `freshness_status` (`stale` -> `freshness_status="stale"` + `verification_status="unverified"`), kept `simulated_verified` for synthetic fixtures, and separated `scenario_id` (`SC-001`..`SC-005`) from `scenario_type`. | Proposed by M2; pending M4 review |

---

## 2. Additional Phase 0B Decisions & Rationale

- **D-06 (`administrator` Role Name):** Adopted `administrator` per Phase 0B contract specification (superseding Phase 0A doc reference `panchayat_admin`).
- **D-07 (Separate Pre-Report Media Upload Endpoint):** Added `POST /api/v1/reports/media` (`multipart/form-data`) returning `media_id` + short-lived signed URL before `POST /api/v1/reports` (`application/json`). Reason: clean OpenAPI 3.1 binary schema separation, MIME/size rejection (`415`/`413`) before DB write, and clean attachment reuse.
- **D-08 (Justified MapLibre & Handover Endpoints):** Added `/villages/{id}/nodes`, `/villages/{id}/residential-access` (privileged role-restricted), `/villages/{id}/observations`, `/simulations/scenarios`, and `/routes/handover` directly from inspecting `VillageMap.tsx` and `RoutingEngineProtocol`.
- **D-09 (Git Ancestry Finding):** `feature/backend` (`0d079c7`) and `origin/feature/gis-routing` (`4ddab18`) have disjoint Git histories (no merge base). Member 4 should rebase onto `main` before merging.

---

## 3. Pending Cross-Team Confirmations

1. **Member 1 (Frontend):** Confirm `POST /api/v1/reports/media` -> `POST /api/v1/reports` two-step upload flow, standard `{data, meta}` / `{error, meta}` envelopes, and Supabase Auth Bearer JWT header usage.
2. **Member 3 (AI/ML):** Confirm provisional `app.intelligence` Python signatures, `VisionAnalysisResult`, `VoiceAnalysisResult`, `VehicleSuitabilityAssessment`, and `EvidenceAssessment` schemas plus runtime dependency list.
3. **Member 4 (GIS/Routing):** Confirm whether `interfaces.py` (`RoadNode`, `RoadSegment`, `VerificationStatus`, `SimulationRequest`) will be widened/updated or bridged via Member 2's service-layer adapter, and confirm `/api/v1/routes/calculate` + `/api/v1/simulations/monsoon` endpoint alignment.
