# GaonReach — Emergency Handover Intelligence Guide (Phase 5)

## 1. Reachable Network & Boundary Detection (`reachability.py`, `access_boundary.py`)
- **`analyze_reachability()`** performs directed BFS (`nx.descendants`) over the vehicle-eligible `MultiDiGraph` from `origin_node_id`, reporting reachable/unreachable nodes, physical segments (never double-counted), facilities, and residential access points.
- **`detect_access_boundary()`** intersects forward vehicle-reachable nodes from `origin` with reverse-reachable nodes from `destination` *outside* the reachable region on the baseline graph, isolating only boundary edges relevant to the blocked destination.

## 2. Handover Candidate Validation & Ranking (`handover.py`)
Synthetic demonstration candidates live in `datasets/gis/synthetic/handover_candidates.json` (`HP-001` at `N-026`, `HP-002` at `N-007`, plus unverified `HP-003`/`HP-004`).
- Candidates are evaluated for: `verification_state` (`field_verified`, `simulated_verified`, `unverified`, `unknown`, `rejected`), vehicle reachability from `origin`, and connected mapped network path to `destination` (respecting active closures).
- **Ranking priority:** `(verification_rank, remaining_network_distance_m, vehicle_route_cost, candidate_id)`. Unverified candidates are never promoted to operational recommendations.
- **Safety & Uncertainty:** Remaining mapped distance is explicitly labelled *"Remaining mapped network distance — access unverified"* with `remaining_access_verified: false` and `requires_human_confirmation: true`. Straight-line geodesic distance is reported separately as `straight_line_distance_m`.

## 3. Unified Accessibility Engine (`accessibility_analysis.py`)
`engine.analyse_accessibility(...)` combines reference route, primary vehicle route, diverse alternatives, reachability, boundary detection, and handover evaluation, classifying outcomes with `AccessibilityStatus` (`DIRECT_ROUTE_AVAILABLE`, `ALTERNATIVE_ROUTE_AVAILABLE`, `VEHICLE_RESTRICTED`, `DESTINATION_DISCONNECTED`, `INSUFFICIENT_EVIDENCE`, `HANDOVER_CANDIDATE_AVAILABLE`, `NO_ELIGIBLE_HANDOVER`, `INVALID_LOCATION`).
