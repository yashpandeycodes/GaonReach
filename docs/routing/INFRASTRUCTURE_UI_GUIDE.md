# Phase 7 Infrastructure Map Integration Guide

## Ownership and status

The GeoJSON and JSON exports are ready for Member 1's MapLibre layers. This
guide does not add or modify frontend code. Fetch the API response or load the
generated fixtures under `datasets/gis/processed/infrastructure/`; do not
recompute graph analyses in the browser.

## GeoJSON sources

`InfrastructureEngine.export_geojson()` produces:

| File | Geometry / content | Suggested rendering |
|---|---|---|
| `vulnerability_overlay.geojson` | Every physical road, priority and dependency properties | Road line layer styled by `priority_category` |
| `critical_roads.geojson` | Roads with category `critical` | Emphasized line layer above base roads |
| `structural_bridges.geojson` | Topological bridge segments | Bridge/critical-link overlay; keep physical bridge annotation distinct |
| `critical_junctions.geojson` | Articulation/junction points and affected IDs | Point layer with affected destination counts |
| `restoration_candidates.geojson` | Hypothetical simulated restoration roads | Dashed or otherwise explicitly simulated line layer |
| `isolated_destinations.geojson` | Residential access points newly affected in a road-failure priority analysis | Separate warning markers; do not describe as population |

All six are GeoJSON FeatureCollections in WGS84 longitude/latitude coordinates.
The four JSON files are `infrastructure_summary.json`,
`road_priority_ranking.json`, `vehicle_comparison.json`, and
`scenario_comparison.json`.

## Properties and display rules

The road overlay carries `segment_id`, `priority_category`,
`priority_score`, `score_components`, `affected_residential_count`,
`affected_facility_count`, `alternative_available`, `average_detour_m`,
`network_dependency`, `vehicle`, `scenario`, `is_structural_bridge`,
`is_simulated`, and an explanation. Result IDs and limitations are retained in
the nested response properties for detail panels.

Use `priority_category` colors from the exported summary/config:

| Category | Color |
|---|---|
| `critical` | `#dc2626` |
| `high` | `#f97316` |
| `medium` | `#f59e0b` |
| `low` | `#16a34a` |
| `insufficient_information` | `#64748b` |
| restoration candidate | `#2563eb` |

Always distinguish simulated data from observed/verified evidence. Label a
restoration overlay as a what-if, not an actual road repair. A critical class
is a decision-support flag for human inspection, not an instruction to dispatch
or repair. Explain that residential IDs are synthetic mapped access points and
not household or population estimates.
Road and junction failure impacts are counterfactual simulations even when
`scenario` is `normal`; use their `is_simulated` property rather than inferring
that a hypothetical failure is observed from the scenario name. The summary's
`is_simulation` flag only indicates a non-normal scenario overlay.

## Interaction recommendations

- Filter/refresh the displayed analysis when vehicle or scenario changes.
- Keep road selection on stable `segment_id`; show the score components,
detour/access effects, review flags, and explanation in a detail panel.
- In a restoration panel, show pre/post accessibility and the remaining
restricted road IDs. If no destinations reconnect, show the measured zero
benefit rather than implying success.
- If `search_complete` is false in pair results, disclose the bounded search
coverage and do not label it a global optimum.
- Retain empty and insufficient-information states; never render missing values
as zero measured risk without an explicit UI label.

Member 2's transport proposal is in
[INFRASTRUCTURE_API_GUIDE.md](./INFRASTRUCTURE_API_GUIDE.md). The engine
implementation and limitations are documented in
[INFRASTRUCTURE_ENGINE_GUIDE.md](./INFRASTRUCTURE_ENGINE_GUIDE.md).
