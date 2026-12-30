# GaonReach — Verified Demonstration Scenarios (Phase 1)

All values below were **computed directly by NetworkX** on the generated Anandapur Demo Village (`V-001`) topology and recorded in `datasets/gis/processed/network_summary.json`. No route lengths or impacts are hardcoded.

---

## Demonstration A — Shortest Route vs. Narrow-Lane Bypass

- **Origin:** `N-001` (West Main Village Entrance)
- **Destination:** `N-011` (`F-001` Primary Health Centre)
- **Vehicle Category (for Phase 4):** Compare `two_wheeler` vs. `ambulance` / `fire_truck`
- **Relevant Segments:** Narrow lane `R-011` (`width_m: 2.2 m`, mixed surface, poor drainage) vs. wide bypass `R-003`, `R-004`, `R-012`, `R-013` (all `≥ 4.0 m`, paved/concrete)
- **Scenario File:** `datasets/gis/scenarios/normal.json`
- **Actual Computed Results:**
  - Shortest path (uses narrow `R-011`): `N-001 → N-002 → N-003 → N-009 → N-010 → N-011` (`R-001, R-002, R-008, R-009, R-011`) = **969.42 m**
  - Wide bypass (excludes `< 2.5 m` lanes): `N-001 → N-002 → N-003 → N-004 → N-005 → N-012 → N-011` (`R-001, R-002, R-003, R-004, R-012, R-013`) = **1,269.20 m** (**+299.78 m**)
- **Why the Topology Produces This:** The northern shortcut via Temple Lane (`N-010`) cuts diagonally across to `N-011`, saving ~300 m, while the paved Panchayat–School corridor stays wider and better drained.

---

## Demonstration B — Monsoon Rerouting

- **Origin:** `N-001` (West Main Village Entrance)
- **Destination:** `N-022` (`F-004` Community Centre & `F-006` Anganwadi Centre)
- **Vehicle Category (for Phase 4):** `ambulance` / `car`
- **Relevant Segments:** Waterlogging-prone `R-027` (Pond-Side Road) closed; dry detour via `R-003`, `R-004`, `R-029` (concrete/paved)
- **Scenario File:** `datasets/gis/scenarios/localized_waterlogging.json` (`SC-003`)
- **Actual Computed Results:**
  - Baseline dry route (uses `R-027`): `N-001 → N-002 → N-019 → N-020 → N-021 → N-022` (`R-001, R-023, R-024, R-028, R-027`) = **976.63 m**
  - Detour route (after `R-027` closure): `N-001 → N-002 → N-003 → N-004 → N-005 → N-022` (`R-001, R-002, R-003, R-004, R-029`) = **1,045.26 m** (**+68.63 m**)
- **Why the Topology Produces This:** The southern pond-side track is slightly shorter than the central spine, so closing `R-027` naturally forces traffic onto the paved main road and concrete `R-029`.

---

## Demonstration C — Disconnected Residential Cluster (Critical Bridge)

- **Reference Facility:** `F-001` Primary Health Centre (`N-011`)
- **Scenario File:** `datasets/gis/scenarios/bridge_closure.json` (`SC-004`)
- **Closed Segment:** `R-007` (Canal Bridge, `is_bridge: true`)
- **Actual Computed Results:**
  - **Disconnected Nodes (5):** `N-008`, `N-029`, `N-030`, `N-031`, `N-032`
  - **Disconnected Residential Access Points (3):** `H-009` (Household Access I), `H-010` (Household Access J), `H-011` (Household Access K)
  - **Disconnected Facilities (1):** `F-007` (Emergency Assembly Point)
- **Why the Topology Produces This:** The entire East Canal Cluster forms an internal loop (`N-008, N-029, N-030, N-031, N-032`), but connects across the canal solely via `R-007`.

---

## Demonstration D — Emergency Handover Candidate

- **Origin:** `N-001` (West Main Village Entrance)
- **Handover Candidate Node:** `N-026` (South Lane Handover Point, `is_handover_candidate: true`)
- **Restricted Destination:** `N-027` (`H-008` Household Access H)
- **Closed Segment:** `R-035` (South Restricted Final Lane, `width_m: 1.9 m`, dirt, damaged)
- **Scenario File:** `datasets/gis/scenarios/restricted_final_lane.json` (`SC-005`)
- **Actual Computed Results:**
  - `N-026` remains **reachable** (`true`) from `N-001`
  - `N-027` (`H-008`) becomes **isolated** (`true`) when `R-035` is restricted
- **Why the Topology Produces This:** `N-026` is served by two gravel/paved links (`R-036` and `R-037`), whereas `N-027` is accessible only via the final restricted dirt lane `R-035`. *(Note: synthetic handover candidate, not a verified emergency site.)*

---

## Demonstration E — Infrastructure Prioritisation (Bridge Impact Ranking)

Graph bridge detection (`nx.bridges`) naturally identifies **6 critical connecting segments** with distinct downstream impacts when removed individually from `N-001`:

| Rank | Segment ID | Disconnected Residential | Disconnected Facilities | Note |
|---|---|---|---|---|
| 1 | `R-001` | 12 | 8 | Single main approach entrance spine |
| 2 | `R-007` | 3 | 1 (`F-007`) | Single Canal Bridge to East Canal Cluster |
| 3 | `R-016` | 1 | 0 | Single access link to `N-014` (`H-001`) |
| 4 | `R-035` | 1 | 0 | Final restricted lane to `N-027` (`H-008`) |
| 5 | `R-046` | 1 | 0 | Single access lane to `N-033` (`H-012`) |
| 6 | `R-047` | 0 | 0 | Farm spur dead-end (`N-034`) |

---

## Demonstration F — Uncertain, Conflicting & Stale Evidence

`datasets/gis/synthetic/observations.json` includes explicit edge cases separate from permanent road geometry:
- **Stale / Unknown:** `OBS-008` (`R-016`) and `OBS-009` (`R-019`) dated November 2026 (`verification_state: "stale"`, `condition: "unknown"`).
- **Conflicting Reports:** `R-027` has both a newer waterlogging report (`OBS-004`, `unverified`) and an older dry report (`OBS-005`, `disputed`).
- **Obstruction:** `OBS-007` (`R-044`) reports temporary debris narrowing East Cluster Loop South.
- **Simulated Verification:** `OBS-001` (`R-001`) uses `verification_state: "simulated_verified"` — never labelled as real-world verified.

---

## Recommended Hackathon Live Demo Sequence
1. **Show `normal.json` vs. `localized_waterlogging.json`:** `N-001 → N-022` (976.63 m → 1,045.26 m detour).
2. **Show vehicle-aware bypass:** `N-001 → N-011` (969.42 m narrow lane vs. 1,269.20 m wide paved bypass).
3. **Show `bridge_closure.json`:** Closing `R-007` immediately isolates East Canal Cluster (`H-009, H-010, H-011` + `F-007`).
4. **Show `restricted_final_lane.json`:** Ambulance stops at handover candidate `N-026` before narrow lane `R-035`.
