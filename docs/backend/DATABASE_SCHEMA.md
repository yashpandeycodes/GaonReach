# GaonReach — Database Schema & Spatial Architecture (`Phase 2C`)

> **Status:** Complete — ORM Design (`Phase 2C`) & Live Initial Migration (`Phase 2D`, Revision `20261230_0001`) Applied & Developer-Verified.
> **Immutability Notice:** Initial migration `20261230_0001` has been applied to live Supabase (`PostgreSQL 17.12`, `PostGIS 3.3.7` in `extensions`) and is immutable; future schema changes must use new Alembic revisions.

---

## 1. Complete Table Inventory

| # | Table | PK | Spatial Column (`SRID 4326`) | Indexes | FKs | Unique | Check | Deletion Policy |
|---:|---|---|---|---:|---:|---:|---:|---|
| 1 | `villages` | `id (UUID)` | `center_geom (POINT)` | 1 | 0 | 1 | 2 | Root (`RESTRICT` from children) |
| 2 | `profiles` | `id (UUID)` | — | 2 | 1 | 0 | 2 | `village_id SET NULL`; manual `auth.users` FK in 2D |
| 3 | `road_nodes` | `id (UUID)` | `geom (POINT)` | 2 | 1 | 2 | 3 | `village_id RESTRICT` |
| 4 | `road_segments` | `id (UUID)` | `geom (LINESTRING)` | 4 | 3 | 2 | 8 | `village_id` & endpoint nodes `RESTRICT` |
| 5 | `facilities` | `id (UUID)` | `geom (POINT)` | 3 | 2 | 1 | 3 | `village_id` & `access_node_id RESTRICT` |
| 6 | `landmarks` | `id (UUID)` | `geom (POINT)` | 3 | 2 | 2 | 2 | `village_id` & `node_id RESTRICT` |
| 7 | `residential_access_points` | `id (UUID)` | `geom (POINT)` | 2 | 2 | 1 | 2 | `village_id` & `node_id RESTRICT` |
| 8 | `road_observations` | `id (UUID)` | — | 2 | 3 | 1 | 6 | `village_id`/`segment_id`/`report_id RESTRICT` |
| 9 | `reports` | `id (UUID)` | `gps_geom (POINT)` | 3 | 4 | 1 | 4 | `reporter_id`/`village_id`/`segment_id`/`landmark_id RESTRICT` |
| 10 | `report_media` | `id (UUID)` | — | 2 | 3 | 2 | 4 | `uploaded_by`/`village_id`/`report_id RESTRICT` |
| 11 | `ai_analyses` | `id (UUID)` | — | 2 | 2 | 0 | 7 | `report_id`/`media_id RESTRICT` |
| 12 | `verifications` | `id (UUID)` | — | 2 | 2 | 0 | 3 | `report_id`/`reviewer_id RESTRICT` (append-only) |
| 13 | `route_history` | `id (UUID)` | — | 2 | 4 | 0 | 4 | `requester_id SET NULL`; `village_id`/nodes `RESTRICT` |
| 14 | `simulation_history` | `id (UUID)` | — | 2 | 4 | 0 | 5 | `requester_id SET NULL`; `village_id`/nodes `RESTRICT` |
| **Total** | **14 tables** | **UUID** | **7 spatial columns** | **32** | **33** | **13** | **55** | **Audit-preserving (`RESTRICT`)** |

---

## 2. Mermaid Entity-Relationship Diagrams

### 2.1 Identity and Profiles
```mermaid
erDiagram
    VILLAGES ||--o{ PROFILES : "optional home village"
    PROFILES {
        uuid id PK "matches Supabase auth.users.id"
        varchar display_name
        varchar role "citizen | emergency_responder | administrator"
        uuid village_id FK "nullable, ON DELETE SET NULL"
        varchar status "active | pending | suspended"
        varchar preferred_language "nullable"
        timestamptz created_at
        timestamptz updated_at
    }
```

### 2.2 Village Geographical Network
```mermaid
erDiagram
    VILLAGES ||--o{ ROAD_NODES : "contains"
    VILLAGES ||--o{ ROAD_SEGMENTS : "contains"
    VILLAGES ||--o{ FACILITIES : "contains"
    VILLAGES ||--o{ LANDMARKS : "contains"
    VILLAGES ||--o{ RESIDENTIAL_ACCESS_POINTS : "contains"
    ROAD_NODES ||--o{ ROAD_SEGMENTS : "start_node & end_node (same village)"
    ROAD_NODES ||--o{ FACILITIES : "access_node_id (same village)"
    ROAD_NODES ||--o{ LANDMARKS : "node_id nullable (same village)"
    ROAD_NODES ||--o{ RESIDENTIAL_ACCESS_POINTS : "node_id (same village)"

    VILLAGES {
        uuid id PK
        varchar village_code UK "e.g. V-001"
        varchar name
        varchar district "nullable"
        varchar state
        varchar country_code "default IN"
        geometry center_geom "POINT 4326"
        jsonb bounding_box "nullable"
        varchar provenance
        boolean is_synthetic
        varchar dataset_version "nullable"
        text disclaimer "nullable"
        timestamptz reference_timestamp "nullable"
    }
    ROAD_NODES {
        uuid id PK
        uuid village_id FK
        varchar node_code "unique per village, e.g. N-001"
        varchar name
        varchar node_type
        geometry geom "POINT 4326"
        boolean is_entry_point
        boolean is_handover_candidate
        varchar provenance
        varchar verification_status
        boolean is_synthetic
    }
    ROAD_SEGMENTS {
        uuid id PK
        uuid village_id FK
        varchar segment_code "unique per village, e.g. R-001"
        uuid start_node_id FK
        uuid end_node_id FK
        varchar name
        geometry geom "LINESTRING 4326"
        double length_m "strictly > 0"
        double width_m "nullable, > 0 when present"
        varchar surface "nullable"
        varchar road_type
        varchar baseline_condition
        boolean is_bidirectional
        boolean is_bridge
        boolean waterlogging_prone
        varchar drainage_quality "nullable"
        jsonb physical_restrictions "nullable"
        boolean is_closed_confirmed
        varchar provenance
        varchar verification_status
        boolean is_synthetic
    }
```

### 2.3 Citizen Reporting and Evidence
```mermaid
erDiagram
    PROFILES ||--o{ REPORTS : "submits"
    PROFILES ||--o{ REPORT_MEDIA : "uploads"
    VILLAGES ||--o{ REPORTS : "scopes"
    VILLAGES ||--o{ ROAD_OBSERVATIONS : "scopes"
    ROAD_SEGMENTS ||--o{ REPORTS : "optional matched segment"
    ROAD_SEGMENTS ||--o{ ROAD_OBSERVATIONS : "observes"
    LANDMARKS ||--o{ REPORTS : "optional matched landmark"
    REPORTS ||--o{ REPORT_MEDIA : "attaches (same village)"
    REPORTS ||--o{ ROAD_OBSERVATIONS : "optional origin"

    REPORTS {
        uuid id PK
        uuid reporter_id FK
        uuid village_id FK
        uuid segment_id FK "nullable"
        uuid landmark_id FK "nullable"
        geometry gps_geom "POINT 4326"
        varchar issue_category
        text description
        varchar landmark_text "nullable"
        timestamptz observed_at
        varchar workflow_status
        varchar ai_analysis_status
        varchar verification_status
    }
    REPORT_MEDIA {
        uuid id PK
        uuid uploaded_by FK
        uuid village_id FK
        uuid report_id FK "nullable until attached"
        varchar media_type "image | voice"
        varchar mime_type
        varchar storage_bucket
        varchar storage_object_path "internal server-only"
        integer size_bytes "1..10485760"
        varchar attachment_status "unattached | attached | expired"
        timestamptz uploaded_at
        timestamptz expires_at
        timestamptz attached_at "nullable"
    }
    ROAD_OBSERVATIONS {
        uuid id PK
        varchar observation_code "nullable, e.g. OBS-001"
        uuid village_id FK
        uuid segment_id FK
        uuid report_id FK "nullable"
        varchar source_type
        varchar condition
        varchar severity
        double confidence "nullable 0..1"
        varchar verification_status
        varchar provenance
        boolean is_synthetic
        text description
        timestamptz observed_at
        timestamptz expires_at "nullable"
    }
```

### 2.4 AI Analysis and Verification
```mermaid
erDiagram
    REPORTS ||--o{ AI_ANALYSES : "analyzed by"
    REPORT_MEDIA ||--o{ AI_ANALYSES : "optional source media"
    REPORTS ||--o{ VERIFICATIONS : "reviewed by"
    PROFILES ||--o{ VERIFICATIONS : "reviewer"

    AI_ANALYSES {
        uuid id PK
        uuid report_id FK
        uuid media_id FK "nullable, same report"
        varchar analysis_type "vision | voice | passability | evidence_assessment"
        varchar status "not_requested | pending | completed | failed | unavailable"
        jsonb structured_payload "nullable"
        double confidence "nullable 0..1"
        varchar provenance "always ai_inferred"
        boolean requires_human_verification "always true"
        varchar model_provider "nullable"
        varchar model_version "nullable"
        integer processing_duration_ms "nullable"
        varchar failure_category "nullable"
        timestamptz completed_at "nullable"
    }
    VERIFICATIONS {
        uuid id PK
        uuid report_id FK
        uuid reviewer_id FK
        varchar decision "confirmed | rejected | needs_review | disputed"
        varchar previous_verification_status
        varchar new_verification_status
        boolean is_closed_confirmed
        text reviewer_notes "nullable"
        jsonb evidence_observation_ids
        timestamptz verified_at
    }
```

### 2.5 Routing and Simulation
```mermaid
erDiagram
    VILLAGES ||--o{ ROUTE_HISTORY : "logs routes"
    VILLAGES ||--o{ SIMULATION_HISTORY : "logs simulations"
    PROFILES ||--o{ ROUTE_HISTORY : "optional requester"
    PROFILES ||--o{ SIMULATION_HISTORY : "optional requester"
    ROAD_NODES ||--o{ ROUTE_HISTORY : "origin & destination"
    ROAD_NODES ||--o{ SIMULATION_HISTORY : "origin & destination"

    ROUTE_HISTORY {
        uuid id PK
        uuid requester_id FK "nullable"
        uuid village_id FK
        varchar vehicle_category
        uuid origin_node_id FK "nullable"
        uuid destination_node_id FK "nullable"
        varchar outcome "route_found | handover_available | no_feasible_route | insufficient_evidence"
        double total_distance_m "nullable >= 0"
        double estimated_duration_s "nullable >= 0"
        jsonb recommended_route_snapshot "nullable"
        jsonb alternatives_snapshot
        jsonb handover_snapshot "nullable"
        boolean contains_residential_access
        timestamptz created_at
    }
    SIMULATION_HISTORY {
        uuid id PK
        uuid requester_id FK "nullable"
        uuid village_id FK
        varchar scenario_code "nullable, e.g. SC-001"
        varchar scenario_type
        boolean is_preset
        varchar vehicle_category
        uuid origin_node_id FK "nullable"
        uuid destination_node_id FK "nullable"
        jsonb parameters
        jsonb affected_segments_snapshot
        jsonb baseline_result_snapshot "nullable"
        jsonb simulated_result_snapshot
        jsonb disconnected_destinations_snapshot
        jsonb comparison_metrics "nullable"
        varchar provenance "always simulated"
        boolean is_simulated "always true"
    }
```

---

## 3. Identifier, Spatial, and Enum Design Decisions

1. **Dual-Key Strategy (UUID PK + Village-Scoped External Codes):**
   - Every table uses a `UUID` primary key (`id`), while GIS entities store stable village-scoped external codes (`village_code`: `V-001`, `node_code`: `N-001`, `segment_code`: `R-001`, `facility_code`: `F-001`, `landmark_code`: `L-001`, `access_code`: `H-001`, `observation_code`: `OBS-001`).
   - Composite `UniqueConstraint("village_id", "id")` + composite `ForeignKeyConstraint` guarantees that segments, facilities, landmarks, residential access points, reports, observations, routes, and simulations can NEVER reference nodes/segments from another village.
2. **Enum Persistence (`VARCHAR` + `CHECK`):**
   - All enums use `String(n)` + `CheckConstraint` enforcing exact lowercase `StrEnum` values instead of PostgreSQL native `CREATE TYPE ... AS ENUM` so provisional Member 3/4 changes remain migration-friendly.
3. **Spatial Reference System & PostGIS `extensions` Schema:**
   - All 7 geometry columns use `SRID=4326` (`WGS84`, `[longitude, latitude]`) with single GeoAlchemy2 GiST indexes (`spatial_index=True`, zero duplicate indexes).
   - Distance calculations in metres must cast to `geography` (e.g., `ST_Distance(a::geography, b::geography)`) or project to a metric UTM zone (never raw degree arithmetic).
   - Because PostGIS lives in Supabase's `extensions` schema and GeoAlchemy2 compiles `geometry(...)` unqualified, Phase 2D Alembic `env.py` must run `SET LOCAL search_path TO public, extensions;` inside each migration transaction (never altering database-wide `search_path`). Avoid creating user tables inside `extensions` and keep `extensions.spatial_ref_sys` excluded in Alembic `include_object`.
4. **Authentication, Composite Deletion Policy, Audit Retention & Privacy:**
   - `profiles.id` has no random `default` or `server_default` and MUST be populated explicitly from the authenticated Supabase `auth.users.id`; the cross-schema FK (`profiles.id -> auth.users(id) ON DELETE RESTRICT`) will be added via reviewed Phase 2D Alembic DDL so `Base.metadata` remains self-contained without declaring `auth.users`.
   - All **15 composite FKs** (out of **33** FKs total across `road_segments`, `facilities`, `landmarks`, `residential_access_points`, `reports`, `report_media`, `road_observations`, `ai_analyses`, `route_history`, and `simulation_history`) use `ON DELETE RESTRICT` so standard PostgreSQL `ON DELETE SET NULL` never attempts to null a non-nullable `village_id`. Single-column nullable FKs (`profiles.village_id`, `route_history.requester_id`, `simulation_history.requester_id`) safely use `ON DELETE SET NULL`.
   - `reports`, `report_media`, `ai_analyses`, `verifications`, and `road_observations` use `ON DELETE RESTRICT` to prevent destructive audit cascades. Operationally, user deactivation sets `profiles.status = 'suspended'` rather than hard-deleting `auth.users` rows.
   - `residential_access_points` stores zero resident PII; `report_media` never stores raw blobs or permanent signed/public URLs and keeps `storage_bucket` / `storage_object_path` strictly server-side.
5. **Deterministic Phase 2D Table Creation Order (Acyclic):**
   - `villages` -> `profiles` (+ deferred external FK to `auth.users.id`) -> `road_nodes` -> `facilities` -> `landmarks` -> `residential_access_points` -> `road_segments` -> `route_history` -> `simulation_history` -> `reports` -> `report_media` -> `road_observations` -> `verifications` -> `ai_analyses`. Drop order reverses this list cleanly (`cascade` not required).
6. **Simulation Scenario Vocabulary Separation (Database Conflict Resolved):**
   - `simulation_history`'s `JSONB` columns (`parameters`, `affected_segments_snapshot`, `baseline_result_snapshot`, `simulated_result_snapshot`, `disconnected_destinations_snapshot`, `comparison_metrics`) accommodate Member 4's Monsoon Simulator and accessibility outputs (`a44373f`).
   - Three distinct scenario vocabularies are explicitly separated:
     - **Public HTTP API (`contracts/schemas/common.schema.json`, unchanged):** `normal`, `heavy_rain`, `waterlogging`, `custom_closure`.
     - **GIS Runtime (`app/routing/simulation/models.py` `ScenarioType`, finalized 9 values):** `normal`, `light_rain`, `moderate_rain`, `heavy_rain`, `extreme_rain`, `localized_waterlogging`, `bridge_closure`, `restricted_final_lane`, `custom_closure`.
     - **Database Storage (`simulation_history.scenario_type` CHECK constraint):** all **10** distinct lowercase values (`normal`, `light_rain`, `moderate_rain`, `heavy_rain`, `extreme_rain`, `waterlogging`, `localized_waterlogging`, `bridge_closure`, `restricted_final_lane`, `custom_closure`), kept strictly separate from `scenario_code` (`SC-001`..).
   - No lossy collapsing is performed (`light_rain`/`moderate_rain`/`extreme_rain` remain distinct, `waterlogging` and `localized_waterlogging` stay distinct, and `bridge_closure`/`restricted_final_lane` are not collapsed into `custom_closure` in DB storage). Runtime HTTP-to-GIS mapping (`Phase 7`) preserves scenario IDs.
7. **Phase 2D Initial Migration (`20261230_0001` — Live Applied & Immutable):**
   - Initial Alembic migration added the cross-schema FK `fk_profiles_id_auth_users` (`33` ORM + `1` Auth = `34` total FKs), executed `SET LOCAL search_path TO public, extensions` inside the transaction, enabled RLS and revoked `PUBLIC`/`anon`/`authenticated`/`service_role` direct privileges on all `14` application tables plus `public.alembic_version`. Developer manual verification confirmed `15` tables with RLS enabled, `0` invalid indexes, `0` unvalidated constraints, and `70 passed` automated tests. Any future schema adjustments require a new Alembic revision. See [DATABASE_MIGRATIONS.md](file:///D:/GaonReach/docs/backend/DATABASE_MIGRATIONS.md).
