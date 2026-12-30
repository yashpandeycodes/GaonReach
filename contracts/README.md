# GaonReach — Shared API & Integration Contracts (`contracts/`)

> **Contract Version:** `0.1.0` (Draft / Proposed for Cross-Team Ratification)
> **OpenAPI Specification:** `3.1.0` ([openapi.yaml](file:///d:/GaonReach/contracts/openapi.yaml))
> **JSON Schema Dialect:** `Draft 2020-12` ([schemas/](file:///d:/GaonReach/contracts/schemas/))
> **API Prefix:** `/api/v1`

---

## 1. Contract Status & Ownership

- **Canonical Owner:** Member 2 (Backend, Database & Integration Lead) owns `contracts/`.
- **Status (`0.1.0`):** Technically implemented and automated-validated by Member 2; **cross-team sign-off from Members 1, 3, and 4 is pending**. Do not claim teammate approval until explicitly confirmed.
- **Change Control:** Any modification to public endpoints, shared schemas, enums, identifiers, or cross-module boundaries requires updating [CHANGELOG.md](file:///d:/GaonReach/contracts/CHANGELOG.md) and running `validate_contracts.py` + `pytest backend/tests/integration/test_contracts.py`.

---

## 2. Directory Layout

```text
contracts/
├── README.md                   # Governance, conventions, and versioning rules
├── CHANGELOG.md                # Contract change history and review status
├── openapi.yaml                # OpenAPI 3.1.0 specification (24 operations)
├── schemas/                    # 20 JSON Schema Draft 2020-12 definitions
├── examples/                   # Machine-readable JSON fixtures mapped to schemas
├── integration/                # Cross-team interface, mapping, enum, and decision docs
└── scripts/
    └── validate_contracts.py   # Offline contract & schema validator
```

---

## 3. Core Data & API Conventions

1. **Naming & Prefix:** All public endpoints live under `/api/v1`; all JSON keys use `snake_case`.
2. **Envelope:** Success payloads wrap typed `data` + `meta` (`request_id`, UTC `timestamp`); errors wrap `error` (`code`, `message`, `details`) + `meta`.
3. **Units:** Distances and widths use **metres** (`length_m`, `width_m`, `total_distance_m`, `remaining_distance_m`); areas use **square metres**; durations use **seconds** (`estimated_duration_s`).
4. **Geospatial:** Coordinates follow **WGS84 (`EPSG:4326`)** in **`[longitude, latitude]`** order (`lon` in `[-180, 180]`, `lat` in `[-90, 90]`).
5. **Timestamps:** Timezone-aware ISO 8601 (`Z` or explicit offset) accepted on input; backend serializes timestamps in **UTC (`Z`)**. Timezone-less timestamps are rejected.
6. **Identifiers:** Preserve GIS dataset identifiers (`V-001`, `N-001`, `R-001`, `F-001`, `L-001`, `H-001`, `OBS-001`, `SC-001`) and use RFC 4122 UUIDs for user profiles, reports, media, AI analyses, and verification records.
7. **Provenance & Uncertainty:** Separate `provenance`, `verification_status`, `freshness_status`, `condition`, `suitability`, `workflow_status`, and `scenario_type`. Unknown measurements remain `null` or `unknown`; synthetic/simulated records always preserve their flags.
8. **Security:** Supabase Auth Bearer JWT verified server-side; client-supplied role, owner, or verification fields are ignored/rejected.

---

## 4. Cross-Team Integration Documents

- [FRONTEND_CONTRACT.md](file:///d:/GaonReach/contracts/integration/FRONTEND_CONTRACT.md) — Member 1 API, auth, media upload, and MapLibre alignment
- [AI_CONTRACT.md](file:///d:/GaonReach/contracts/integration/AI_CONTRACT.md) — Member 3 provisional Python & HTTP AI contracts
- [GIS_CONTRACT.md](file:///d:/GaonReach/contracts/integration/GIS_CONTRACT.md) — Member 4 routing, MapLibre, and simulation alignment
- [DATA_MAPPING.md](file:///d:/GaonReach/contracts/integration/DATA_MAPPING.md) — Lossless mappings across GIS datasets, API contracts, and `interfaces.py`
- [ENUMS.md](file:///d:/GaonReach/contracts/integration/ENUMS.md) — Canonical enumerations and Member 4/Member 3 reconciliation
- [DECISION_LOG.md](file:///d:/GaonReach/contracts/integration/DECISION_LOG.md) — Confirmed conventions, resolved GIS discrepancies, and pending decisions

---

## 5. Offline Validation

```powershell
.\backend\.venv\Scripts\python.exe contracts\scripts\validate_contracts.py
.\backend\.venv\Scripts\python.exe -m pytest backend\tests\integration\test_contracts.py -v
```
