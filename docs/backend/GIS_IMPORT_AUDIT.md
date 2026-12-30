# GaonReach — GIS Dataset Inspection & Database Import Compatibility Audit (`Phase 2E.1`)

> **Audit Scope:** Strictly read-only offline inspection and compatibility analysis. No importer files were created, no database connections or writes were performed, no teammate files were modified, and no Git branches/commits were altered.
> **Authoritative Pinned GIS Commit:** `ae4857a64e33fb9689e419a3f16b66e6cece632e` (`origin/feature/gis-routing`, verified via `git rev-parse --verify`).
> **Frontend Commit Inspected:** `970bdb890e7f7aa84eaeeca9e7374d9fafc1a00a` (`origin/member1/frontend`).
> **Intelligence Commit Inspected:** `46f9a7068452fa70ab89b8206f0dcf1a74a88929` (`origin/yash`).

---

## 1. Current Git State & Shared Ancestry Verification

- **Active Branch / HEAD:** `feature/backend` @ `41fecf2` (clean working tree before creating this audit and updating `PHASE_STATUS.md`).
- **Shared Ancestry Verified (`git merge-base`):**
  - `feature/backend` (`41fecf2`) <-> `ae4857a64e33fb9689e419a3f16b66e6cece632e`: `d628d91c399565f0a3c6d14bfb757d71e7d5fe85` (`origin/main`).
  - `feature/backend` (`41fecf2`) <-> `origin/member1/frontend` (`970bdb890e7f7aa84eaeeca9e7374d9fafc1a00a`): `d628d91c399565f0a3c6d14bfb757d71e7d5fe85`.
  - `feature/backend` (`41fecf2`) <-> `origin/yash` (`46f9a7068452fa70ab89b8206f0dcf1a74a88929`): `d628d91c399565f0a3c6d14bfb757d71e7d5fe85`.

---

## 2. Authoritative Dataset Allowlist, Counts & Reproducible SHA-256 Checksums

All measurements were extracted directly in memory from `git show ae4857a64e33fb9689e419a3f16b66e6cece632e:<path>` without `shell=True`.

### 2.1 Strict Seven-File Baseline Import Allowlist (`123` Total Records)

| # | Dataset File | Destination Table | Format | Size (Bytes) | Expected vs. Actual Count | Identifier Field & Set | Unique / Missing / Dup IDs | SHA-256 Digest |
|---:|---|---|---|---:|---:|---|---|---|
| 1 | `datasets/gis/synthetic/village.json` | `villages` | JSON | 775 | `1` / `1` | `village_id`: `V-001` | `1` / `0` / `0` | `d799f388afe9300c9858d5483be609bc9aa4c1141c5c136cd6fa1a7672cae759` |
| 2 | `datasets/gis/synthetic/nodes.geojson` | `road_nodes` | GeoJSON FC | 16390 | `34` / `34` | `id`: `N-001`..`N-034` | `34` / `0` / `0` | `56263d9c2cf55f38a59a82d4f845b476d5a219dd995ffdbfba13afe6df37bee9` |
| 3 | `datasets/gis/synthetic/roads.geojson` | `road_segments` | GeoJSON FC | 42339 | `48` / `48` | `id`: `R-001`..`R-048` | `48` / `0` / `0` | `2d00b8a0106d821a1e0d3fd84054cc5933114afe2066c5e743ad4f87578edacd` |
| 4 | `datasets/gis/synthetic/facilities.geojson` | `facilities` | GeoJSON FC | 5288 | `8` / `8` | `id`: `F-001`..`F-008` | `8` / `0` / `0` | `803a6aa5296b4f872fd7061634da538cd4492a903a5321f02a89298223fc6fa2` |
| 5 | `datasets/gis/synthetic/landmarks.geojson` | `landmarks` | GeoJSON FC | 7253 | `10` / `10` | `id`: `L-001`..`L-010` | `10` / `0` / `0` | `f210a259fabf8109e54235badc392651dfdc59a3f2f4a0d64005cbcedaddd90f` |
| 6 | `datasets/gis/synthetic/residential_access.geojson` | `residential_access_points` | GeoJSON FC | 5403 | `12` / `12` | `id`: `H-001`..`H-012` | `12` / `0` / `0` | `72403af7ac704d3254d91da0e56e341ccc053c4c1cb1248a124e453645d2b23a` |
| 7 | `datasets/gis/synthetic/observations.json` | `road_observations` | JSON | 4214 | `10` / `10` | `observation_id`: `OBS-001`..`OBS-010` | `10` / `0` / `0` | `aa7350824d83e5f42f958143302a14e208a8ed174cad5da6ca566faba3ab7c89` |
| **Total** | **7 allowlisted source files** | **7 tables** | — | **81,662** | **`123` / `123`** | Exact match; 0 unexpected IDs | **123 / 0 / 0** | Pinned baseline manifest |

### 2.2 Inspected Metadata & Authoritative Scenario Definitions (Not Imported into Baseline Rows)

| Category | File Path | Size (Bytes) | Role / Notes | SHA-256 Digest |
|---|---|---:|---|---|
| Metadata | `datasets/gis/synthetic/dataset_metadata.json` | 885 | Version `1.0.0`, seed `42`, `narrow_road_demo_threshold_m: 2.5`; used for audit/version tracking only (`villages.dataset_version`), not a separate record | `a5cad28883104695f2de02b4406624af313578850a48f268ada2177da63d9fb9` |
| Scenario `SC-001` | `datasets/gis/scenarios/normal.json` | 625 | `scenario_type="normal"`, `affected=0`, `rainfall_mm_hr=0` | `882d16ac8e19814ea2bbf1c6a52c7ebed14b6cc7e5d76e1d7c7ecf9fb2409602` |
| Scenario `SC-002` | `datasets/gis/scenarios/heavy_rain.json` | 1876 | `scenario_type="heavy_rain"`, `affected=6`, `rainfall_mm_hr=65` | `2c6984f77f89ad9519e8aeaabc97f224987a6353b9cc1652cd8c117b2e8cd813` |
| Scenario `SC-003` | `datasets/gis/scenarios/localized_waterlogging.json` | 1121 | `scenario_type="waterlogging"`, `affected=2`, `rainfall_mm_hr=35` | `b1ae07cc68d2e54f648f93c2c4cf31bef2bf12dd427f7ce323354fbd20e9a2cf` |
| Scenario `SC-004` | `datasets/gis/scenarios/bridge_closure.json` | 911 | `scenario_type="custom_closure"`, `affected=1` (`simulated_bridge_inundation`) | `10170e24d7f887236ee2202e94c80eea2d5a91b98cc041a1a82288709587cf71` |
| Scenario `SC-005` | `datasets/gis/scenarios/restricted_final_lane.json` | 892 | `scenario_type="custom_closure"`, `affected=1` (`narrow_final_lane`) | `33d0fdce415f3b13e7b1b825416eac23ff67317c4162a07bb32fd50acfb68d2c` |

### 2.3 Explicitly Excluded Datasets (Must NEVER Enter Baseline Ingestion)

- **Demonstration fixtures in `datasets/gis/synthetic/`:** `handover_candidates.json`, `suitability_assessments.json`, `vehicle_profiles.json`.
- **Extended simulator config files in `datasets/gis/scenarios/`:** `light_rain.json`, `moderate_rain.json`, `extreme_rain.json`, `simulation_config.json`, `infrastructure_config.json`.
- **Derived / processed artifacts in `datasets/gis/processed/`:** `village_network.geojson` (combined 112-feature mirror), `network_summary.json`, `demo_vehicle_routes.json`, `precomputed_routes.json`, `processed/phase5/*`, `processed/simulations/*`, `processed/infrastructure/*`.

---

## 3. Pilot Village Metadata, Geospatial & Relational Integrity Findings

- **Pilot Village:** `village_id = "V-001"`, `name = "Anandapur Demo Village"`, `state = "Odisha"`, `country = "India"`, `crs = "EPSG:4326"`, `coordinate_order = ["longitude", "latitude"]`, `is_synthetic = true`, `provenance = "synthetic"`, `reference_timestamp = "2026-12-30T10:00:00+05:30"`, `center = [85.8259, 20.2938]`, `bounding_box.bbox = [85.8185, 20.2882, 85.8333, 20.2994]`.
- **Geospatial Validation (`0` Failures Across All `123` Records):**
  - Every FeatureCollection is valid GeoJSON with finite WGS84 `[longitude, latitude]` coordinates (`[-180, 180]`, `[-90, 90]`), zero empty geometries, and zero points outside `bounding_box.bbox`.
  - All `48` roads have valid LineStrings (`>= 2` vertices), zero duplicate consecutive vertices, zero self-loops (`start_node_id != end_node_id`), all `length_m > 0`, all `width_m > 0` (`0` nulls present in this fixture; importer must preserve `None -> NULL` for future datasets), and endpoint coordinates matching their referenced `start_node_id` / `end_node_id` node coordinates within `< 0.01 m`.
  - WGS84 Vincenty ellipsoid geodesic comparison against stored `length_m`: **0 segments** differed by `> 1.0 m`.
- **Relational Integrity (`0` Orphans / `0` Cross-Village Leaks):**
  - All `48` road `start_node_id`/`end_node_id`, `8` facility `access_node_id`, `10` landmark `node_id`, and `12` residential `node_id` references resolve within `V-001` nodes (`N-001`..`N-034`).
  - All `10` observations (`OBS-001`..`OBS-010`) and all `SC-001`..`SC-005` `affected_segments[].segment_id` resolve within `V-001` roads (`R-001`..`R-048`).
  - External identifiers preserve exact GIS codes (`village_code`, `node_code`, `segment_code`, `facility_code`, `landmark_code`, `access_code`, `observation_code`) alongside deterministic UUIDv5 primary keys (`uuid5(NAMESPACE, "<entity>:<village_id>:<code>")`) so re-imports are deterministic and idempotent.

---

## 4. Complete Source-to-Database Field Mapping (`7` Tables)

Legend: **DIRECT** (as-is) | **RENAMED** (column rename) | **TRANSFORMED** (type/format/FK lookup) | **DERIVED** (computed from source) | **DEFAULTED** (safe explicit baseline/server default) | **OPTIONAL** (`NULL` preserved). *(No `BLOCKED` columns exist.)*

### 4.1 `villages` (`village.json` + `dataset_metadata.json`)

| Destination Column | PG Type | Nullable | Source File / Property | Classification | Transformation / Default / Validation | Lossy? |
|---|---|---|---|---|---|---|
| `id` | `UUID` | No | `village_id` (`V-001`) | DERIVED | Deterministic UUIDv5 `village:V-001` | No |
| `village_code` | `VARCHAR(32)` | No | `village.json: village_id` | RENAMED | `V-001`; unique index enforced | No |
| `name` | `VARCHAR(160)` | No | `village.json: name` | DIRECT | `"Anandapur Demo Village"` | No |
| `district` | `VARCHAR(120)` | Yes | *(absent)* | OPTIONAL | Remains `NULL` (do not invent) | No |
| `state` | `VARCHAR(120)` | No | `village.json: state` | DIRECT | `"Odisha"` | No |
| `country_code` | `VARCHAR(2)` | No | `village.json: country` | TRANSFORMED | `"India"` -> `"IN"` (`char_length=2` CHECK) | Label shortened (`India`->`IN`) |
| `center_geom` | `geometry(POINT,4326)` | No | `village.json: center` | TRANSFORMED | `[lon, lat]` -> `SRID 4326` Point | No |
| `bounding_box` | `JSONB` | Yes | `village.json: bounding_box` | DIRECT | Full bounding_box object stored | No |
| `provenance` | `VARCHAR(32)` | No | `village.json: provenance` | DIRECT | `"synthetic"` (CHECK validated) | No |
| `is_synthetic` | `BOOLEAN` | No | `village.json: is_synthetic` | DIRECT | `true` | No |
| `dataset_version` | `VARCHAR(64)` | Yes | `dataset_metadata.json: version` | DIRECT | `"1.0.0"` | No |
| `disclaimer` | `TEXT` | Yes | `village.json: disclaimer` | DIRECT | Synthetic warning text | No |
| `reference_timestamp` | `TIMESTAMPTZ` | Yes | `village.json: reference_timestamp` | TRANSFORMED | `+05:30` -> UTC `2026-12-30T04:30:00Z` | Offset normalized to UTC |
| `created_at`, `updated_at` | `TIMESTAMPTZ` | No | DB default | DEFAULTED | `now()` | No |

### 4.2 `road_nodes` (`nodes.geojson`)

| Destination Column | PG Type | Nullable | Source Property | Classification | Transformation / Validation | Lossy? |
|---|---|---|---|---|---|---|
| `id` | `UUID` | No | `village_id`, `properties.id` | DERIVED | UUIDv5 `node:V-001:<node_code>` | No |
| `village_id` | `UUID` | No | `properties.village_id` | TRANSFORMED | FK -> `villages.id` | No |
| `node_code` | `VARCHAR(64)` | No | `properties.id` | RENAMED | `N-001`..`N-034`; `(village_id, node_code)` unique | No |
| `name`, `node_type`, `is_entry_point`, `is_handover_candidate`, `verification_status` | varies | No | matching `properties.*` | DIRECT | All 8 `node_type` values & `"unverified"` pass CHECK | No |
| `geom` | `geometry(POINT,4326)` | No | `geometry.coordinates` | TRANSFORMED | `[lon, lat]` -> `SRID 4326` Point | No |
| `provenance`, `source_name` | `VARCHAR` | No/Yes | `properties.source` | RENAMED | `"synthetic"` -> `provenance="synthetic"`, `source_name="synthetic"` | No |
| `is_synthetic` | `BOOLEAN` | No | `properties.source` | DERIVED | `source == "synthetic"` -> `true` | No |
| `source_metadata` | `JSONB` | Yes | `dataset_metadata` / checksum | DERIVED | Optional import version/checksum metadata | No |
| `observed_at` | `TIMESTAMPTZ` | Yes | *(absent)* | OPTIONAL | Remains `NULL` | No |
| `created_at`, `updated_at` | `TIMESTAMPTZ` | No | DB default | DEFAULTED | `now()` | No |

### 4.3 `road_segments` (`roads.geojson`)

| Destination Column | PG Type | Nullable | Source Property | Classification | Transformation / Validation | Lossy? |
|---|---|---|---|---|---|---|
| `id` | `UUID` | No | `village_id`, `properties.id` | DERIVED | UUIDv5 `road:V-001:<segment_code>` | No |
| `village_id` | `UUID` | No | `properties.village_id` | TRANSFORMED | FK -> `villages.id` | No |
| `segment_code` | `VARCHAR(64)` | No | `properties.id` | RENAMED | `R-001`..`R-048`; `(village_id, segment_code)` unique | No |
| `start_node_id`, `end_node_id` | `UUID` | No | `start_node_id`, `end_node_id` | TRANSFORMED | Composite same-village FK -> `road_nodes(village_id, id)`; `start != end` | No |
| `name`, `length_m`, `width_m`, `surface`, `road_type`, `is_bidirectional`, `is_bridge`, `waterlogging_prone`, `drainage_quality`, `verification_status` | varies | `width_m`/`surface`/`drainage_quality` nullable | matching `properties.*` | DIRECT | `length_m > 0`, `width_m IS NULL OR width_m > 0`, enums pass CHECK | No |
| `geom` | `geometry(LINESTRING,4326)` | No | `geometry.coordinates` | TRANSFORMED | LineString vertices `[lon, lat]` -> `SRID 4326` | No |
| `baseline_condition` | `VARCHAR(32)` | No | `properties.condition` | RENAMED | All 7 `RoadCondition` values pass CHECK | No |
| `physical_restrictions` | `JSONB` | Yes | *(absent)* | OPTIONAL | Remains `NULL` | No |
| `is_closed_confirmed` | `BOOLEAN` | No | *(absent)* | DEFAULTED | Explicit `false` (synthetic baseline has no confirmed real closures) | No |
| `provenance`, `source_name`, `is_synthetic` | varies | varies | `properties.source` | RENAMED / DERIVED | `"synthetic"` / `true` | No |
| `source_metadata`, `observed_at` | `JSONB`/`TIMESTAMPTZ` | Yes | *(optional)* | DERIVED / OPTIONAL | Optional metadata; `observed_at=NULL` | No |
| `created_at`, `updated_at` | `TIMESTAMPTZ` | No | DB default | DEFAULTED | `now()` | No |

### 4.4 `facilities` (`facilities.geojson`)

| Destination Column | PG Type | Nullable | Source Property | Classification | Transformation / Validation | Lossy? |
|---|---|---|---|---|---|---|
| `id` | `UUID` | No | `village_id`, `properties.id` | DERIVED | UUIDv5 `facility:V-001:<facility_code>` | No |
| `village_id` | `UUID` | No | `properties.village_id` | TRANSFORMED | FK -> `villages.id` | No |
| `facility_code` | `VARCHAR(64)` | No | `properties.id` | RENAMED | `F-001`..`F-008` | No |
| `access_node_id` | `UUID` | No | `properties.access_node_id` | TRANSFORMED | Composite same-village FK -> `road_nodes(village_id, id)` | No |
| `name`, `category`, `description`, `accessibility_metadata`, `verification_status` | varies | varies | matching `properties.*` | DIRECT | All 8 `category` values pass CHECK | No |
| `geom` | `geometry(POINT,4326)` | No | `geometry.coordinates` | TRANSFORMED | Facility building Point (distinct from `access_node_id`) | No |
| `is_operational` | `BOOLEAN` | Yes | *(absent)* | OPTIONAL | Remains `NULL` | No |
| `provenance`, `source_name`, `is_synthetic` | varies | varies | `properties.source` | RENAMED / DERIVED | `"synthetic"` / `true` | No |
| `source_metadata`, `created_at`, `updated_at` | varies | varies | *(optional/DB)* | OPTIONAL / DEFAULTED | Optional metadata; `now()` | No |

### 4.5 `landmarks` (`landmarks.geojson`)

| Destination Column | PG Type | Nullable | Source Property | Classification | Transformation / Validation | Lossy? |
|---|---|---|---|---|---|---|
| `id` | `UUID` | No | `village_id`, `properties.id` | DERIVED | UUIDv5 `landmark:V-001:<landmark_code>` | No |
| `village_id` | `UUID` | No | `properties.village_id` | TRANSFORMED | FK -> `villages.id` | No |
| `landmark_code` | `VARCHAR(64)` | No | `properties.id` | RENAMED | `L-001`..`L-010` | No |
| `node_id` | `UUID` | Yes | `properties.node_id` | TRANSFORMED | Composite same-village FK -> `road_nodes(village_id, id)` | No |
| `name`, `category`, `local_aliases`, `hindi_aliases`, `description`, `verification_status` | varies | varies | matching `properties.*` | DIRECT | UTF-8 Hindi Devanagari arrays preserved | No |
| `geom` | `geometry(POINT,4326)` | No | `geometry.coordinates` | TRANSFORMED | Point `SRID 4326` | No |
| `provenance`, `source_name`, `is_synthetic` | varies | varies | `properties.source` | RENAMED / DERIVED | `"synthetic"` / `true` | No |
| `created_at`, `updated_at` | `TIMESTAMPTZ` | No | DB default | DEFAULTED | `now()` | No |

### 4.6 `residential_access_points` (`residential_access.geojson`)

| Destination Column | PG Type | Nullable | Source Property | Classification | Transformation / Validation | Lossy? |
|---|---|---|---|---|---|---|
| `id` | `UUID` | No | `village_id`, `properties.id` | DERIVED | UUIDv5 `residential:V-001:<access_code>` | No |
| `village_id` | `UUID` | No | `properties.village_id` | TRANSFORMED | FK -> `villages.id` | No |
| `access_code` | `VARCHAR(64)` | No | `properties.id` | RENAMED | `H-001`..`H-012` | No |
| `restricted_label` | `VARCHAR(160)` | No | `properties.name` | RENAMED | `"Household Access A"`..`"L"` (zero PII) | No |
| `cluster_name` | `VARCHAR(120)` | No | `properties.cluster` | RENAMED | Cluster label preserved | No |
| `node_id` | `UUID` | No | `properties.node_id` | TRANSFORMED | Composite same-village FK -> `road_nodes(village_id, id)` | No |
| `geom` | `geometry(POINT,4326)` | No | `geometry.coordinates` | TRANSFORMED | Point `SRID 4326` (RLS protected) | No |
| `provenance`, `source_name`, `is_synthetic`, `verification_status` | varies | varies | `properties.source`, `verification_status` | RENAMED / DIRECT / DERIVED | `"synthetic"` / `true` / `"unverified"` | No |
| `created_at`, `updated_at` | `TIMESTAMPTZ` | No | DB default | DEFAULTED | `now()` | No |

### 4.7 `road_observations` (`observations.json`)

| Destination Column | PG Type | Nullable | Source Property | Classification | Transformation / Validation | Lossy? |
|---|---|---|---|---|---|---|
| `id` | `UUID` | No | `village_id`, `observation_id` | DERIVED | UUIDv5 `observation:V-001:<observation_code>` | No |
| `observation_code` | `VARCHAR(64)` | Yes | `observation_id` | RENAMED | `OBS-001`..`OBS-010` | No |
| `village_id` | `UUID` | No | top-level `village_id` (`V-001`) | TRANSFORMED | FK -> `villages.id` | No |
| `segment_id` | `UUID` | No | `segment_id` (`R-...`) | TRANSFORMED | Composite same-village FK -> `road_segments(village_id, id)` | No |
| `report_id` | `UUID` | Yes | *(absent)* | OPTIONAL | `NULL` (synthetic baseline observation) | No |
| `source_type`, `condition`, `severity`, `is_synthetic`, `description` | varies | No | matching item fields | DIRECT | All enum values pass CHECK | No |
| `confidence` | `FLOAT` | Yes | *(absent)* | OPTIONAL | Remains `NULL` (never invent confidence) | No |
| `provenance` | `VARCHAR(32)` | No | top-level `provenance` (`"synthetic"`) | DIRECT | Always `"synthetic"` even on `OBS-001` | No |
| `verification_status` | `VARCHAR(32)` | No | `verification_state` | TRANSFORMED | `simulated_verified`, `unverified`, `disputed` direct; `"stale"` (`OBS-008`, `OBS-009`) -> `"unverified"` (normalized per `ENUMS.md` — see §5) | Preserved in `evidence_metadata` |
| `observed_at` | `TIMESTAMPTZ` | No | `observed_at` (`+05:30`) | TRANSFORMED | Converted to UTC `datetime`; never overwritten with `now()` | Offset normalized to UTC |
| `expires_at` | `TIMESTAMPTZ` | Yes | *(absent)* | OPTIONAL | Remains `NULL` | No |
| `evidence_metadata` | `JSONB` | Yes | `verification_state`, `reference_timestamp` | DERIVED | Stores `{"raw_verification_state": ..., "freshness_status": "stale"\|..., "reference_timestamp": "2026-12-30T10:00:00+05:30"}` | No |
| `created_at` | `TIMESTAMPTZ` | No | DB default | DEFAULTED | `now()` | No |

---

## 5. Enum, Semantic, Timestamp & Provenance Rules

- **Zero Blocking Enum Mismatches:**
  - `node_type` (8/8 types), `road_type` (7/7 types), `surface` (5/5 observed types), `condition`/`baseline_condition` (7/7 types), `category` (`facilities`, 8/8 types), `source_type` (`observations`, 3/6 allowed types: `community_report`, `voice_report_placeholder`, `historical_placeholder`), `severity` (5/6 types), `drainage_quality` (`good`/`fair`/`poor`, `VARCHAR(32)`), and `provenance` (`synthetic`) match applied PostgreSQL `CHECK` constraints cleanly.
- **Preserved Semantic Separations (`simulated_verified` vs. `stale` vs. `synthetic`):**
  - `OBS-001` keeps `provenance="synthetic"`, `is_synthetic=true`, and `verification_status="simulated_verified"` (never promoted to `"confirmed"`).
  - `OBS-008` and `OBS-009` carry `verification_state="stale"` (an evidence freshness attribute, NOT a verification status enum in PostgreSQL); per [ENUMS.md](file:///D:/GaonReach/contracts/integration/ENUMS.md) and [DATA_MAPPING.md](file:///D:/GaonReach/contracts/integration/DATA_MAPPING.md), the importer sets `verification_status="unverified"` (matching their `condition="unknown"`, `source_type="historical_placeholder"` description) while preserving `"raw_verification_state": "stale"` and `"freshness_status": "stale"` inside `evidence_metadata`, plus exact historical `observed_at` timestamps (`2026-11-15T04:30:00Z`, `2026-11-10T04:00:00Z`).
  - `roads.geojson` has `condition="unknown"` on `5` segments; preserved verbatim as `baseline_condition="unknown"` (never coerced to `"normal"` or `"passable"`).
- **Timestamp & Reproducibility Strategy:**
  - Convert all `+05:30` source ISO 8601 timestamps to timezone-aware UTC (`+00:00` / `Z`). Never replace `observed_at` or `reference_timestamp` with `datetime.now()`. For reproducible demos, future analytics/simulation services compute freshness relative to `villages.reference_timestamp` (`2026-12-30T04:30:00Z`) when running synthetic dataset comparisons.

---

## 6. Simulation Scenario Handling Recommendation

- Keep `datasets/gis/scenarios/{normal,heavy_rain,localized_waterlogging,bridge_closure,restricted_final_lane}.json` file-based at runtime (loaded read-only via pinned/local scenario loader in Phase 7).
- **Do NOT seed `simulation_history`** with scenario definition files (`simulation_history` is reserved strictly for actual executed simulation audit records).
- Confirmed rules preserved: `SC-003` keeps `scenario_type="waterlogging"` (mapping to GIS `localized_waterlogging`), `SC-004`/`SC-005` preserve distinct IDs under `custom_closure`, `light_rain`/`moderate_rain`/`extreme_rain` stay distinct (`10`-value DB enum), and `simulation_config.json` / extended rainfall configs remain simulator configuration files rather than baseline records.

---

## 7. Latest Member 1 Frontend Inspection (`origin/member1/frontend` @ `970bdb8`)

Inspected `frontend/src/services/{README.md,api-client.ts,villages.service.ts,reports.service.ts,routes.service.ts,simulations.service.ts,verification.service.ts,analytics.service.ts}` and `frontend/src/lib/{contracts/{enums,types,adapters}.ts,canonical-village.ts,canonical-data/*}`:
- **Canonical Baseline Alignment:** Member 1's `canonical-data/{village.json,roads.json,facilities.json,landmarks.json}` match pinned `ae4857a` **byte-for-byte** (`V-001` `"Anandapur Demo Village"`, `R-001`..`R-048`, `F-001`..`F-008`, `L-001`..`L-010`).
- **Observed API Adapter Work Needed Later (Phase 4–9; non-blocking for Phase 2E.2 importer):**
  1. `routes.service.ts` currently posts `origin: { type: "Point", coordinates }` whereas `contracts/schemas/routing.schema.json` `RouteEndpointRef` expects `{ node_id }` or `{ coordinates: [lon, lat] }`.
  2. `reports.service.ts` `uploadReportMedia` sends `media_type: "photo" | "voice"`, whereas `contracts/schemas/media.schema.json` & DB constraint expect `"image" | "voice"`.
  3. `reports.service.ts` `listReports` unwraps `CanonicalReportSummary[]` whereas `contracts/schemas/report.schema.json` expects `{ items, pagination }`.
  4. `truck` vs. `fire_truck` (`toCanonicalVehicle` intentionally blocks `"truck"` pending UI label update) and `needs_info` -> `disputed` mapping remain UI/contract items for later integration phases.

---

## 8. Proposed Importer Architecture for Phase 2E.2 (Not Yet Implemented)

1. **Canonical Location (Member 2 Owned):**
   - Package: `database/seed/gis_importer.py` + `database/seed/__main__.py` (`python -m database.seed.gis_importer` or `database/seed/` module importable with `PYTHONPATH=D:\GaonReach\backend;D:\GaonReach`).
2. **Dual Source Adapters (Read-Only, Zero Dataset Duplication on `feature/backend`):**
   - **Mode A (Default until Member 4 merges into `main`):** Pinned Git adapter reading **only** the 7 allowlisted paths via `subprocess.run(["git", "show", f"{pinned_commit}:{rel_path}"], check=True, capture_output=True)` (argument list, **`shell=False`**), verified against expected SHA-256 checksums (`PINNED_COMMIT = "ae4857a64e33fb9689e419a3f16b66e6cece632e"`). Does **not** import/execute Member 4 Python modules.
   - **Mode B (Explicit local override / post-merge):** `--source-dir <path>` validating only the exact 7 allowlisted filenames in the provided directory (never recursive globbing) and verifying SHA-256 checksums against the pinned manifest unless explicitly acknowledged.
3. **Validation, Identity & Spatial Pipeline (Offline Dry-Run Before Any DB Access):**
   - Validate JSON/GeoJSON schemas, finite `[lon, lat]` WGS84 bounds, non-empty geometries, positive lengths/nullable widths, all FK/enum invariants, and deterministic **UUIDv5** primary keys under a fixed GaonReach UUID namespace (`"village:V-001"`, `"node:V-001:N-001"`, `"road:V-001:R-001"`, `"facility:V-001:F-001"`, `"landmark:V-001:L-001"`, `"residential:V-001:H-001"`, `"observation:V-001:OBS-001"`).
   - Default mode is **offline `--dry-run`** producing a structured summary (`counts`, checksum verification status, constraint checks, UUID preview) without opening a DB connection. Live persistence requires explicit `--apply` flag + `MIGRATION_DATABASE_URL` or explicit opt-in DB URL (`NullPool` + `SET LOCAL search_path TO public, extensions`, never touching `.env` silently in tests).
4. **Dependency Order, Idempotency & Operational Data Protection:**
   - Single atomic transaction order: `villages` -> `road_nodes` -> `road_segments` -> `facilities` -> `landmarks` -> `residential_access_points` -> `road_observations`. Complete rollback on any error.
   - Upsert keyed on stable village-scoped external codes / deterministic IDs (`villages.village_code`, `(village_id, *_code)`): **only** update baseline geometry/attributes on rows where `is_synthetic IS TRUE` AND `provenance = 'synthetic'` AND `verification_status IN ('unverified', 'simulated_verified', 'disputed')` (or insert missing synthetic baseline rows).
   - **Strict Operational Guard:** **Never** update, overwrite, or delete rows in `reports`, `report_media`, `ai_analyses`, `verifications`, `profiles`, `route_history`, `simulation_history`, or any non-synthetic / admin-verified (`confirmed`, `rejected`) records.
5. **Testing Plan for Phase 2E.2:**
   - Offline unit/integration tests (`backend/tests/integration/test_gis_importer_offline.py`): source checksum verification, dry-run summary, deterministic UUIDv5 repeatability, `stale`->`unverified` + `evidence_metadata` preservation, unknown/nullable preservation, transaction rollback mock, and operational record non-overwrite guard.
   - Opt-in live test (`GAONREACH_RUN_LIVE_DB_TESTS=1`): gated idempotent import + repeat-import assertion without corrupting operational tables.

---

## 9. Blockers & Pending Teammate Confirmations

- **Phase 2E.2 Blockers:** **None.** All `123` baseline records, `7` files, checksums, geometries, FKs, and enums are 100% compatible with revision `20261230_0001`.
- **Non-Blocking Later-Phase Confirmations (Phases 4–9):** Member 4 `same_location` runtime payload (`Phase 7`), Member 1 frontend DTO fixes (`RouteEndpointRef` shape, `"image"` vs `"photo"` media_type, `ReportListResponse` pagination unwrap).

---

## 10. Final Readiness Verdict

**READY FOR PHASE 2E.2** (GIS Dataset Importer Implementation).
