# GaonReach — Canonical Enumerations & Mapping (`ENUMS.md`)

All seven domain concepts below are kept **strictly separate** and MUST NOT be collapsed into a single status column or field.

---

## 1. User Roles (`UserRole`)
| Canonical Value | Notes |
|---|---|
| `citizen` | Community reporter; cannot self-assign privileged roles. |
| `emergency_responder` | Accesses emergency routing, handover, passability, and residential access endpoints. |
| `administrator` | Authoritative report verification and Panchayat analytics (`administrator` supersedes Phase 0A doc term `panchayat_admin`). |

---

## 2. Vehicle Categories (`VehicleCategory`)
Matches Member 4 `VehicleCategory` (`constants.py` & `road.types.ts`) identically:
- `ambulance`
- `car`
- `two_wheeler`
- `fire_truck`

---

## 3. Road Condition (`RoadCondition`)
Matches Member 4 `RoadCondition`:
- `normal`, `potholes`, `damaged`, `muddy`, `waterlogging`, `obstruction`, `unknown`

---

## 4. Road Surface (`RoadSurface`)
Aligned with `datasets/gis/synthetic/roads.geojson` + explicit unknown:
- `paved`, `concrete`, `gravel`, `dirt`, `mixed`, `unknown`
- *Mapping note:* `DATA_CONTRACT_PROPOSAL.md` docstring mentions `"earthen"`, which maps to `"dirt"` if encountered; absent/null surfaces remain `null` or `"unknown"`.

---

## 5. Separated Status Dimensions (7 Concepts)

### 5.1 Data Origin / Provenance (`DataProvenance`)
- `observed`, `simulated`, `ai_inferred`, `verified`, `synthetic`, `unknown`
- **Rule:** Synthetic data (`is_synthetic: true`) MUST keep `provenance: "synthetic"` even when `verification_status: "simulated_verified"`.

### 5.2 Human Verification Status (`HumanVerificationStatus`)
- `unverified`, `pending_review`, `community_reported`, `simulated_verified`, `confirmed`, `disputed`, `rejected`
- **Member 4 Mapping (`constants.VerificationStatus` vs `road.types.ts`):**
  - `road.types.ts` includes `simulated_verified` and `stale`.
  - `stale` in `observations.json` (`OBS-008`, `OBS-009`) maps to `freshness_status: "stale"` + `verification_status: "unverified"` only because those synthetic placeholders have no prior human verification.
  - **Staleness Preservation Rule:** Aging an observation to `freshness_status: "stale"` MUST NOT overwrite or silently erase a previously established `verification_status` (e.g., a `confirmed` observation that ages remains `verification_status: "confirmed"` with `freshness_status: "stale"`).
  - `simulated_verified` is preserved explicitly so synthetic baseline checks (`OBS-001`) are never confused with real-world `confirmed` field inspections.
  - **Rule:** Unverified or `simulated_verified` records NEVER promote to `confirmed` automatically or set real-world `is_closed_confirmed: true`.

### 5.3 Evidence Freshness (`EvidenceFreshness`)
- `fresh`, `aging`, `stale`, `unknown`
- **Rule:** A `stale` observation is retained with an explicit freshness warning and its original verification history intact rather than silently deleted or reset.

### 5.4 Vehicle Suitability (`VehicleSuitability`)
- `passable`, `caution`, `impassable`, `unknown`

### 5.5 Report Workflow Status (`ReportWorkflowStatus`)
- `submitted` -> `ai_analyzing` -> `pending_verification` -> `verified` | `rejected` | `disputed`
- **AI Independence:** `ai_analysis_status` (`not_requested`, `pending`, `completed`, `failed`, `unavailable`) is tracked separately from `workflow_status` and `verification_status`.

### 5.6 Simulation Scenario Type (`SimulationScenarioType`)
- `normal`, `heavy_rain`, `waterlogging`, `custom_closure`
- Separated from `scenario_id` (`SC-001`..`SC-005`) so `SC-004` (`bridge_closure.json`) and `SC-005` (`restricted_final_lane.json`) cleanly share `scenario_type: "custom_closure"` without collapsing their identities.
