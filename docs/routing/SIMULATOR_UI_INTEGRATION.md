# GaonReach — Simulator UI Integration Guide (Member 1)

## 1. Controls to Wire
- **Scenario selector:** `normal`, `light_rain`, `moderate_rain`, `heavy_rain`, `extreme_rain`, `localized_waterlogging`, `bridge_closure`, `restricted_final_lane`, `custom_closure`.
- **Rainfall intensity slider:** `0` to `100` (label clearly as *"Synthetic Severity Index (0–100)"*, not mm/hr).
- **Vehicle selector:** `two_wheeler`, `car`, `ambulance`, `fire_truck`.
- **Origin / Destination:** Node IDs from `VillageMap` selection (`N-001`..`N-034`).
- **Actions:** **Run Simulation** (`POST /api/v1/simulations/monsoon`) and **Reset Simulation** (re-fetch or clear `activeScenario` & simulated routes).

## 2. Response Fields & Map Overlays
Sample precomputed payloads are in `datasets/gis/processed/simulations/heavy_rain.json` and `bridge_closure.json`:
- `map_overlays.route_overlays`: `RouteOverlayItem[]` (`reference` baseline, `primary` simulated, `alternative` simulated) → pass directly to `VillageMap` `routes` prop.
- `map_overlays.affected_segments_geojson`: GeoJSON `FeatureCollection` with `segment_id`, `original_condition`, `simulated_condition`, `temporary_state`, `closed`, `vulnerability_index`, `impact_index`, `restriction_reason`, `is_simulated`.
- `map_overlays.isolated_residential_geojson` & `isolated_facilities_geojson`: GeoJSON `Point` markers for newly isolated destinations.
- `map_overlays.handover_marker_geojson`: Point marker when handover is available (`requires_human_confirmation: true`).
- `baseline` vs. `simulated` & `accessibility_metrics`: household/facility counts, percentages, `accessibility_change_percentage_points`, `explanations[]`, and mandatory `limitations[]` banner.
