# GaonReach — Live Database Verification & Regression Testing (`Phase 2E.4` & `Phase 2F`)

> **Verification Scope:** `Phase 2E` live baseline seeding manually completed & verified by the developer (`123` inserted, repeat run `0` inserted / `123` skipped, zero conflicts, dataset `1.0.0`, pilot village `V-001`). `Phase 2F` opt-in live database integrity tests in [test_live_database_integrity.py](file:///D:/GaonReach/backend/tests/integration/test_live_database_integrity.py) and [test_postgis_connectivity.py](file:///D:/GaonReach/backend/tests/integration/test_postgis_connectivity.py) are **Completed & Verified Live** by the developer (`121 passed, 0 failed, 0 skipped, 1 existing StarletteDeprecationWarning in 24.39s`).
> **Target Database:** Supabase PostgreSQL `17.12` (Mumbai, Session Pooler) | **PostGIS:** `3.3.7` (`extensions` schema) | **Alembic Head:** `20261230_0001`

---

## 1. Developer-Verified Live GIS Import Results (`Phase 2E.3`)

Executed manually twice by the developer against the target GaonReach Supabase database using pinned commit `ae4857a64e33fb9689e419a3f16b66e6cece632e` (`dataset_version = 1.0.0`):

### 1.1 First Execution (Initial Seed)
- **Planned:** `123` | **Inserted:** `123` | **Skipped:** `0` | **Conflicted:** `0`
- **Persistence Status:** `committed` | **SSL Active:** `YES` | **Exit Code:** `0`

### 1.2 Second Execution (Idempotency Proof)
- **Planned:** `123` | **Inserted:** `0` | **Skipped:** `123` | **Conflicted:** `0`
- **Database Writes Performed:** `NO` | **Persistence Status:** `committed` | **Exit Code:** `0`

### 1.3 Verified Baseline Counts (`V-001` — `Anandapur Demo Village`)

| Table | Identifier Prefix / Range | Verified Baseline Count | Spatial Column (`SRID 4326`) |
|---|---|---:|---|
| `villages` | `V-001` | `1` | `center_geom` (`POINT`) |
| `road_nodes` | `N-001`..`N-034` | `34` | `geom` (`POINT`) |
| `road_segments` | `R-001`..`R-048` | `48` | `geom` (`LINESTRING`) |
| `facilities` | `F-001`..`F-008` | `8` | `geom` (`POINT`) |
| `landmarks` | `L-001`..`L-010` | `10` | `geom` (`POINT`) |
| `residential_access_points` | `H-001`..`H-012` | `12` | `geom` (`POINT`) |
| `road_observations` | `OBS-001`..`OBS-010` | `10` | *(none)* |
| **Total Baseline Records** | — | **`123`** | **6 seeded spatial layers (+ `reports.gps_geom` = 7 total)** |

Manual SQL record-count verification passed.

---

## 2. Verification Strategy: Offline vs. Opt-In Live Execution

| Mode | Trigger | Credentials / Network | What Is Verified |
|---|---|---|---|
| **Offline Default (`115 passed, 6 skipped`)** | `GAONREACH_RUN_LIVE_DB_TESTS` unset (or `!= "1"`) | **Never** loads `backend/.env` or opens sockets | OpenAPI/JSON contracts, FastAPI health/config/middleware/errors, SQLAlchemy metadata & DDL compilation, Alembic offline SQL (`--sql`), GIS importer source/validation/mapping/mocked persistence, read-only SQL guard rejections, client-TLS vs. pooler diagnostics, timeout diagnostics, and consolidated ACL query structure. All `6` live DB tests skip cleanly. |
| **Opt-In Live (`Phase 2F`: `121 passed, 0 failed, 0 skipped` in `24.39s`)** | `$env:GAONREACH_RUN_LIVE_DB_TESTS = "1"` | Uses `DATABASE_URL` **only** (never `MIGRATION_DATABASE_URL`); requires `.supabase.co`/`.supabase.com`, `sslmode=verify-full`, client `pgconn.ssl_in_use`, `postgres` DB, `public` schema, and `auth.users` | Server-enforced `READ ONLY` inspection against live Supabase: all `6` live checks — (1) PostgreSQL & PostGIS connectivity, (2) schema/migration/constraints/indexes, (3) `123`-record `V-001` baseline identity & FKs, (4) PostGIS geometry & geography geodesic checks, (5) synthetic provenance/freshness/SQL `NULL` `JSONB` checks, and (6) RLS + table/column privilege lockdown. |

---

## 3. Read-Only Safety & Test Coverage ([test_live_database_integrity.py](file:///D:/GaonReach/backend/tests/integration/test_live_database_integrity.py))

1. **Read-Only, TLS & Bounded Timeout Enforcement:**
   - Separates connection timeout (`25.0s`), PostgreSQL `SET LOCAL statement_timeout = '30000'` (`30.0s`), and overall post-connect verification session timeout (`90.0s`) with sanitized timeout diagnostics (stage, query purpose, elapsed time, and threshold without leaking credentials or bound parameters).
   - Verifies genuine client-side TLS directly from Psycopg 3's `raw_connection.driver_connection.pgconn.ssl_in_use` (handling Supabase Session Pooler TLS termination cleanly, while recording `pg_stat_ssl` only as an optional server-hop diagnostic), then executes inside `SET TRANSACTION READ ONLY`, `SET LOCAL search_path TO public, extensions`, `rollback()`, and `engine.dispose()`.
   - Client-side `_assert_read_only_sql()` permits only single conventional `SELECT` statements (multiline safe) and `3` explicit transaction-local setup `SET` statements, rejecting semicolons/multi-statement SQL, comments, writable CTEs, unauthorized `SET` statements, and mutating/DDL/DCL keywords (`INSERT`, `UPDATE`, `DELETE`, `TRUNCATE`, `DROP`, `ALTER`, `CREATE`, `GRANT`, `REVOKE`, `MERGE`, `COPY`, `INTO`, etc.).
   - Residential coordinates are checked strictly inside PostgreSQL predicates; assertion failures report only codes (`H-001`..`H-012`), never raw residential coordinates.
2. **Schema Coverage (`test_live_schema_migration_constraints_and_indexes` — `5` queries):**
   - `pg_class` + `public.alembic_version` (`20261230_0001`), `14` application tables, `14` primary keys, `34` foreign keys (`15` composite FKs), `13` unique constraints, `55` CHECK constraints, `32` explicit indexes (`7` GiST + `25` explicit B-tree, excluding implicit constraint-backing indexes via `pg_constraint.conindid`), `0` unvalidated constraints, `0` invalid indexes, `7` spatial geometry columns verified directly on `pg_attribute` via `extensions.postgis_typmod_srid`/`extensions.postgis_typmod_type` (`SRID 4326`), and `fk_profiles_id_auth_users` targeting `auth.users(id)` with `ON DELETE RESTRICT`.
3. **GIS Baseline Integrity (`test_live_gis_baseline_identity_and_referential_integrity`):**
   - Scoped strictly to `village_code = 'V-001'` and `EXPECTED_ID_SETS` so future operational villages or user reports never break baseline checks; validates `123` records, deterministic UUIDv5 matching, and same-village FKs.
4. **PostGIS Geodesic Integrity (`test_live_postgis_spatial_geometry_and_geodesic_integrity`):**
   - Schema-qualified `extensions.*` functions (`ST_SRID`, `GeometryType`, `ST_IsEmpty`, `ST_IsValid`, `ST_Distance`, `ST_Length`) over `CAST(... AS extensions.geography)` in metres (`<= 0.01 m` node endpoint snapping tolerance; `<= 1.0 m` geodesic road length tolerance), positive `length_m` and nullable `width_m`, `start_node_id <> end_node_id`, and `V-001` bounding box containment (verifying no lon/lat reversal).
5. **Provenance, Evidence & Snapshot Separation (`test_live_provenance_evidence_freshness_and_jsonb_nulls`):**
   - **Immutable checks:** `provenance = 'synthetic'`, `is_synthetic = true`, `dataset_version = '1.0.0'`, `reference_timestamp`, preserved historical UTC `observed_at` (`OBS-008`, `OBS-009`), `"stale"` metadata keys, `confidence IS NULL`, and true SQL `NULL` (`IS NULL`) on `road_segments.physical_restrictions`.
   - **Initial-state snapshot checks:** Verifies `OBS-001 == 'simulated_verified'` and `OBS-005 == 'disputed'` while `verification_status` has not yet moved to human-finalized `'confirmed'`/`'rejected'`, plus `5` segments with `baseline_condition = 'unknown'`.
6. **RLS & Access Control (`test_live_rls_and_role_privileges_read_only` — `4` queries):**
   - Confirms RLS enabled on all `15` tables (`14` app + `alembic_version`) and `0` permissive `pg_policies`, zero effective grants across `has_table_privilege` (`SELECT`, `INSERT`, `UPDATE`, `DELETE`) and `has_any_column_privilege` (`SELECT`, `INSERT`, `UPDATE`, `REFERENCES`) for `anon`, `authenticated`, and `service_role`, and zero unexpected `PUBLIC`/role ACL grants via `pg_class.relacl` (`acldefault('r', c.relowner)` for `NULL`, `CAST(NULL AS aclitem[])` for explicitly empty 0-D arrays) and `pg_attribute.attacl` (`aclexplode`).

---

## 4. Manual PowerShell Verification Commands

Run manually in Windows PowerShell 5.1 from `D:\GaonReach` to execute the opt-in live suite against Supabase:

```powershell
# 1. Inspect or run opt-in live integrity + connectivity checks cleanly
$env:GAONREACH_RUN_LIVE_DB_TESTS = "1"
try {
    .\backend\.venv\Scripts\python.exe -m pytest backend\tests\integration\test_postgis_connectivity.py backend\tests\integration\test_live_database_integrity.py -v
}
finally {
    Remove-Item Env:GAONREACH_RUN_LIVE_DB_TESTS -ErrorAction SilentlyContinue
}
```

Or run the entire integration suite with live tests enabled:

```powershell
$env:GAONREACH_RUN_LIVE_DB_TESTS = "1"
try {
    .\backend\.venv\Scripts\python.exe -m pytest backend\tests\integration -v
}
finally {
    Remove-Item Env:GAONREACH_RUN_LIVE_DB_TESTS -ErrorAction SilentlyContinue
}
```

---

## 5. Known Limitations & Future Schema Evolution

- **Owner-Role RLS Bypass (Does Not Replace Application Authorization Tests):** Live verification executes through `DATABASE_URL` as the schema owner/table-owner role, which bypasses PostgreSQL RLS. Passing owner-role checks confirm RLS enablement and revoked Data API/role privileges, **not** ordinary application-user isolation; owner-role database verification does **not** replace future Phase 3+ application authorization tests (Supabase JWT validation, API RBAC, and a dedicated non-owner `BYPASSRLS`-free runtime role).
- **No Destructive Live Constraint Tests:** Because `test_live_database_integrity.py` runs strictly against the shared Supabase instance inside `SET TRANSACTION READ ONLY`, negative write tests (triggering CHECK/FK rejections directly in PostgreSQL) are intentionally excluded; destructive constraint testing belongs in an isolated ephemeral/CI PostgreSQL instance in later phases.
- **Future Migrations:** Revisions after `20261230_0001` (e.g., adding columns, tables, RLS policies, or runtime roles) must update `EXPECTED_MIGRATION_REVISION` and `PHASE_2_SCHEMA_EXPECTATIONS` in [test_live_database_integrity.py](file:///D:/GaonReach/backend/tests/integration/test_live_database_integrity.py) alongside the new Alembic revision.
