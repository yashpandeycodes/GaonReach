# GaonReach — Cross-Layer Data Mapping (`DATA_MAPPING.md`)

This document defines lossless (and explicitly documented lossy/enriched) transformations across:
1. **Raw GIS Datasets** (`datasets/gis/synthetic/` & `scenarios/*.json`) + **Member 4 MapLibre Types** (`frontend/src/gis/types/`)
2. **Canonical Backend HTTP / OpenAPI Contracts** (`contracts/openapi.yaml` & `contracts/schemas/`)
3. **Member 4 Internal Routing Interfaces** (`backend/app/routing/interfaces.py`)

---

## 1. Identifier Scope & Uniqueness

| Entity | Format | Uniqueness Scope | Example |
|---|---|---|---|
| Village | `V-[0-9A-Za-z_-]+` | Global | `V-001` |
| Road Node | `N-[0-9A-Za-z_-]+` | Unique per `(village_id, id)` | `N-001` |
| Road Segment | `R-[0-9A-Za-z_-]+` | Unique per `(village_id, id)` | `R-001` |
| Essential Facility | `F-[0-9A-Za-z_-]+` | Unique per `(village_id, id)` | `F-001` |
| Landmark | `L-[0-9A-Za-z_-]+` | Unique per `(village_id, id)` | `L-001` |
| Residential Access | `H-[0-9A-Za-z_-]+` | Unique per `(village_id, id)` | `H-001` |
| Road Observation | `OBS-[0-9A-Za-z_-]+` | Unique per `(village_id, observation_id)` | `OBS-001` |
| Simulation Scenario | `SC-[0-9A-Za-z_-]+` | Unique per `(village_id, scenario_id)` | `SC-001` |
| User / Report / Media / Verification / AI Analysis | RFC 4122 UUID | Global | `9d3d64b8-7e1b-4c5c-9b88-1d7b1e39a101` |

**Cross-Village Integrity Constraint:** Every `RoadSegment` (`start_node_id`, `end_node_id`), `Facility` (`access_node_id`), `Landmark` (`node_id`), and `ResidentialAccessPoint` (`node_id`) MUST reference a `RoadNode` belonging to the exact same `village_id`.

---

## 2. RoadNode Field Mapping

| Raw `nodes.geojson` / `RoadNodeProperties` | Canonical API (`node.schema.json`) | Member 4 `interfaces.RoadNode` | Transformation Notes |
|---|---|---|---|
| `id` | `id` | `node_id` | Direct rename in routing adapter |
| `village_id` | `village_id` | *(out-of-band graph scope)* | Graph built per village by Member 2 service |
| `name` | `name` | `name` | Lossless |
| `node_type` (`entrance`, `junction`, `residential_access`, `facility_access`, `landmark`, `bridge`, `dead_end`, `handover_candidate`) | `node_type` (same 8 values) | `node_type` (`intersection`, `endpoint`, `landmark`, `facility`, `boundary`) | **Lossy if not aligned:** adapter maps `junction`/`bridge` -> `intersection`, `dead_end` -> `endpoint`, `entrance` -> `boundary`, `facility_access` -> `facility`, `residential_access`/`handover_candidate` -> `endpoint` unless Member 4 widens `Literal` |
| `is_entry_point`, `is_handover_candidate` | `is_entry_point`, `is_handover_candidate` | *(dropped by `extra="forbid"`)* | Preserved in PostGIS & API GeoJSON; stripped by adapter when constructing `interfaces.RoadNode` |
| `source` | `source` + `provenance` + `is_synthetic` | `provenance` (`DataProvenance`) | Adapter maps `source="synthetic"` -> `provenance="synthetic"`, `is_synthetic=True` |
| `verification_status` | `verification_status` | `verification_status` | Lossless via enum mapping |
| *(absent)* | `updated_at` (`null` if absent) | `updated_at` (`None`) | **Never invent `updated_at`** when absent in raw JSON |

---

## 3. RoadSegment Field Mapping

| Raw `roads.geojson` / `RoadSegmentProperties` | Canonical API (`road.schema.json`) | Member 4 `interfaces.RoadSegment` | Transformation Notes |
|---|---|---|---|
| `id` | `id` | `segment_id` | Direct rename in routing adapter |
| `start_node_id` | `start_node_id` | `from_node_id` | Direct rename in routing adapter |
| `end_node_id` | `end_node_id` | `to_node_id` | Direct rename in routing adapter |
| `is_bidirectional` | `is_bidirectional` | `bidirectional` | Direct rename in routing adapter |
| `length_m`, `width_m`, `surface`, `condition` | `length_m`, `width_m`, `surface`, `condition` | `length_m`, `width_m`, `surface`, `condition` | Lossless (`width_m`/`surface` stay `null` when unknown) |
| `road_type`, `is_bridge`, `waterlogging_prone`, `drainage_quality` | Preserved in `road.schema.json` | *(dropped by `extra="forbid"` in `interfaces.RoadSegment`)* | Preserved in PostGIS & public `/roads` GeoJSON for `VillageMap` and Member 3 passability inputs |
| *(absent in `roads.geojson`)* | `is_closed_confirmed` (default `false`) | `is_closed_confirmed` | Computed from confirmed admin verification only |
| `source` | `source` + `provenance` + `is_synthetic` | `provenance` | `source="synthetic"` -> `provenance="synthetic"` |
| `verification_status` | `verification_status` | `verification_status` | Mapped via `ENUMS.md` |
| *(absent in `roads.geojson`)* | `confidence` (`null` if absent) | `confidence` (`None`) | Never fabricate confidence |
| *(absent in `roads.geojson`)* | `observed_at`, `updated_at` (`null` if absent) | `observed_at`, `updated_at` | Never invent missing timestamps |

---

## 4. Observations & Scenarios Mapping

| Source Field | Canonical API Field | Member 4 `interfaces.py` | Transformation Notes |
|---|---|---|---|
| `observations.json`: `source_type` | `source_type` + `provenance` | `provenance` (`DataProvenance`) | When `is_synthetic: true`, `provenance` MUST stay `"synthetic"` even if `source_type="community_report"` |
| `observations.json`: `verification_state` | `verification_status` + `freshness_status` | `verification_status` + `freshness_status` | `"stale"` maps to `freshness_status="stale"` (`OBS-008`/`OBS-009` also have `verification_status="unverified"` as unverified placeholders); staleness NEVER erases genuine `confirmed` verification history |
| `scenarios/*.json`: `scenario_id` + `scenario_type` | `scenario_id` + `scenario_type` | `scenario` (`SimulationScenario`) | Separates identity (`SC-004`, `SC-005`) from type (`custom_closure`) |
| `scenarios/*.json`: `affected_segments` (objects) | `affected_segments` (objects) + `affected_segment_ids` + `closed_segment_ids` | `SimulationRequest.affected_segment_ids` + `custom_closed_segment_ids` | Backend adapter extracts `affected_segment_ids` and `closed=true` IDs into `custom_closed_segment_ids` |

---

## 5. Timestamp & Missing-Value Handling

- **Timezone Normalization:** Source GIS JSON files use `+05:30` (`2026-12-30T10:00:00+05:30`). Backend contracts accept any timezone-aware ISO 8601 input and serialize backend responses in UTC `Z` (`2026-12-30T04:30:00Z`).
- **Missing Values:** Unknown `width_m`, `surface`, `confidence`, `observed_at`, or `updated_at` remain `null`; missing `condition` remains `"unknown"`. Never coerce missing numeric widths/confidences to `0` or `1.0`.
