# GaonReach Contracts Changelog

All notable changes to `contracts/` are documented in this file.

## [0.1.0] - 2026-12-30 (Phase 0B — Proposed Baseline)

### Status
- **Author:** Member 2 (Backend, Database & Integration Lead)
- **Cross-Team Sign-off:** Pending review from Member 1 (Frontend), Member 3 (AI/ML), and Member 4 (GIS/Routing).

### Added
- **OpenAPI 3.1.0 Specification:** `contracts/openapi.yaml` defining 24 operations under `/api/v1` (18 baseline operations from `README.md` + 6 justified operations for MapLibre nodes, residential access, road observations, media uploads, emergency handover points, and simulation scenario discovery).
- **JSON Schema Draft 2020-12 Suite:** 20 modular schema files in `contracts/schemas/` covering shared primitives, errors, auth, villages, nodes, roads, facilities, landmarks, evidence/observations, media uploads, reports, verification, AI vision/voice/passability, routing, handover, monsoon simulation, bottlenecks, and analytics.
- **Example Payloads:** Machine-readable fixtures in `contracts/examples/` mapped to their corresponding JSON Schemas and aligned with Member 4's Anandapur Demo Village (`V-001`) identifiers.
- **Integration & Mapping Documentation:** `contracts/integration/{FRONTEND_CONTRACT,AI_CONTRACT,GIS_CONTRACT,DATA_MAPPING,ENUMS,DECISION_LOG}.md`.
- **Automated Validation:** `contracts/scripts/validate_contracts.py` and `backend/tests/integration/test_contracts.py`.

### Reconciled in 0.1.0 (Provisional Pending Teammate Sign-off)
- Standardized canonical GIS IDs on Phase 1 dataset conventions (`V-001`, `N-001`, `R-001`, `F-001`, `L-001`, `H-001`, `OBS-001`, `SC-001`).
- Preserved Member 4 MapLibre `VillageMap` GeoJSON property keys (`id`, `start_node_id`, `end_node_id`, `is_bidirectional`, `access_node_id`, `local_aliases`, `hindi_aliases`) while documenting adapter mappings to `backend/app/routing/interfaces.py`.
- Reconciled canonical user role `administrator` (superseding Phase 0A doc reference `panchayat_admin`).
- Separated scenario identity (`scenario_id`: `SC-001`..`SC-005`) from scenario type (`scenario_type`: `normal`, `heavy_rain`, `waterlogging`, `custom_closure`).

### Breaking vs. Backward-Compatible Policy (Future Versions)
- **Breaking (requires minor/major version bump before 1.0 or path versioning after 1.0):** removing/renaming fields, tightening enum values, changing HTTP paths, or altering required request properties.
- **Backward-Compatible:** adding optional nullable response fields, adding new endpoints, or adding non-breaking query filters.
