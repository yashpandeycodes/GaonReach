# GaonReach — Database Migrations & Access Control Guide (`Phase 2D`)

> **Phase Status:** **Phase 2D Complete** (`Phase 2D.2` offline authoring & testing verified by Antigravity; `Phase 2D.3–2D.5` live preflight, migration `20261230_0001`, and post-migration verification manually completed by developer).
> **Immutability Rule:** Revision `20261230_0001` has been applied to live Supabase (`PostgreSQL 17.12`, `PostGIS 3.3.7` in `extensions`) and is **immutable**. All future schema or RLS changes must be authored as new Alembic revisions.

---

## 1. Migration Architecture

GaonReach maintains a single canonical Alembic history under `backend/migrations/`:

- [alembic.ini](file:///D:/GaonReach/backend/alembic.ini): Relative `%(here)s/migrations` script location, `path_separator = os`, `file_template = %%(year)d%%(month).2d%%(day).2d_%%(rev)s_%%(slug)s`, and an **empty** `sqlalchemy.url` (zero hardcoded credentials).
- [env.py](file:///D:/GaonReach/backend/migrations/env.py):
  - Imports `Base` from `app.database.base` and registers all `14` ORM models via `import app.models`.
  - **Offline Mode (`--sql`):** Never calls `load_settings()` and never reads `backend/.env`; uses an offline synthetic PostgreSQL dialect URL with `literal_binds=True` and `transactional_ddl=True`.
  - **Online Mode:** Requires `MIGRATION_DATABASE_URL` explicitly via `load_settings()`, **never falls back to `DATABASE_URL`**, uses synchronous `psycopg` 3 + `NullPool` passed straight to `sqlalchemy.create_engine(...)` (preserving `%`-encoded passwords and `sslmode=verify-full` + `sslrootcert`), disposes the engine in `finally`, and sanitizes raised exceptions so credentials cannot appear in logs or tracebacks.
- [20261230_0001_initial_gaonreach_schema.py](file:///D:/GaonReach/backend/migrations/versions/20261230_0001_initial_gaonreach_schema.py): Explicit, reproducible `op.create_table` / `op.create_index` / `op.execute` operations creating all `14` application tables (`33` ORM FKs + `1` manual Supabase Auth FK = `34` FKs, `13` unique constraints, `55` CHECK constraints, `32` explicit indexes including `7` GiST spatial indexes) without calling `Base.metadata.create_all()`.

---

## 2. Dependency & Initialization Requirements

- Installed in `backend/.venv/` (`backend/requirements.txt`): `alembic>=1.14.0,<2.0` (verified `alembic 1.20.1`).
- Run all Alembic commands from repository root `D:\GaonReach` via:
  ```powershell
  .\backend\.venv\Scripts\python.exe -m alembic -c backend/alembic.ini <command>
  ```
- FastAPI runtime continues using `DATABASE_URL` (Supabase Session Pooler + async `AsyncEngine`), completely independent of Alembic's synchronous `NullPool` connection on `MIGRATION_DATABASE_URL`.

---

## 3. Safe `MIGRATION_DATABASE_URL` Configuration

Configure `MIGRATION_DATABASE_URL` locally in `backend/.env` (never committed) or OS environment only when ready for live execution:

```text
MIGRATION_DATABASE_URL=postgresql+psycopg://USER:URL_ENCODED_PASSWORD@DIRECT_DB_HOST:5432/postgres?sslmode=verify-full&sslrootcert=D:/GaonReach/backend/prod-ca-2021.crt
```

- Direct PostgreSQL connection (port `5432`) is required for DDL advisory/table locks and `SET LOCAL search_path`.
- Always preserve `sslmode=verify-full` and `sslrootcert`.

---

## 4. Supabase & PostGIS Schema Handling

- PostGIS (`3.3.7`) lives in Supabase's `extensions` schema. Both `env.py` online transactions and `20261230_0001` `upgrade()` / `downgrade()` execute:
  ```sql
  SET LOCAL search_path TO public, extensions;
  ```
  inside the active transaction, leaving the database-wide `search_path` untouched.
- `env.py` defines `include_object(...)` to exclude:
  - All non-`public` schemas (`auth`, `storage`, `extensions`, `realtime`, `vault`, `pgbouncer`, `pgsodium`, `supabase_functions`, `supabase_migrations`, `graphql`, `graphql_public`, `net`, `cron`).
  - Extension-owned tables (`spatial_ref_sys`, `geometry_columns`, `geography_columns`, `raster_columns`, `raster_overviews`).
  - `public.alembic_version`.
  - Manually maintained external constraints (`fk_profiles_id_auth_users`) so future `--autogenerate` never proposes dropping them.

---

## 5. Database Access Controls, RLS & Authorization Boundaries

`20261230_0001` applies a strict default-deny initial lockdown inside the same transaction as table creation across all **14** `public.*` tables **plus** `public.alembic_version`:

```sql
ALTER TABLE public.<table_name> ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.<table_name> FROM PUBLIC, anon, authenticated, service_role;
```

- **Zero blanket policies:** No `USING (true)` or `WITH CHECK (true)` policies are created.
- **Database Privileges vs. RLS vs. FastAPI Authorization:**
  1. **PostgreSQL `GRANT`/`REVOKE`:** Prevents direct table queries from `PUBLIC`, `anon`, `authenticated`, and `service_role` over the Supabase Data API.
  2. **Row Level Security (RLS):** Even if direct table grants are added later, RLS denies access unless explicit row-level policies exist.
  3. **Table Ownership & Backend Runtime Role:** The Supabase database migration/runtime role (`postgres` table owner) bypasses RLS unless `FORCE ROW LEVEL SECURITY` is enabled, so **FastAPI application-layer RBAC and resource-ownership checks (Phase 3+) remain mandatory** on every endpoint. Before production hardening, provision a dedicated least-privilege runtime DB role restricted to DML (`SELECT`, `INSERT`, `UPDATE`) without DDL ownership.

---

## 6. Cross-Schema Auth Foreign Key (`profiles -> auth.users`)

- `20261230_0001` adds the manually managed cross-schema foreign key:
  ```sql
  ALTER TABLE public.profiles
  ADD CONSTRAINT fk_profiles_id_auth_users
  FOREIGN KEY (id) REFERENCES auth.users(id) ON DELETE RESTRICT;
  ```
- **Deletion Implications:** `ON DELETE RESTRICT` blocks deleting a user from Supabase `auth.users` while an application `profiles` row exists (preserving audit trails on `reports`, `report_media`, and `verifications`). Operational user deactivation must set `profiles.status = 'suspended'`.

---

## 7. Future Migration Authoring & Rollback Risks

- Wrap explicit `CheckConstraint` names inside migrations with `op.f("ck_...")` so `Base.metadata`'s `NAMING_CONVENTION` never double-prefixes names (`ck_<table>_ck_...`).
- Pass `spatial_index=False` on `geoalchemy2.Geometry(...)` inside `op.create_table(...)` and pair with explicit `op.create_index("idx_...", ..., postgresql_using="gist", schema="public")` so GeoAlchemy2 does not emit duplicate `idx_` indexes.
- **Rollback Risk (`downgrade`):** Executing `downgrade` removes all `14` application tables, `32` indexes, and `fk_profiles_id_auth_users` in reverse dependency order without `CASCADE`—destroying all persisted application data while leaving `auth`, `extensions`, PostGIS, and `alembic_version` intact. Never run `downgrade` lightly against populated environments.

---

## 8. Offline SQL Verification & Phase 2D.3 Live Preflight Checklist

Verify offline without credentials or `.env`:
```powershell
.\backend\.venv\Scripts\python.exe -m alembic -c backend/alembic.ini heads
.\backend\.venv\Scripts\python.exe -m alembic -c backend/alembic.ini history --verbose
.\backend\.venv\Scripts\python.exe -m alembic -c backend/alembic.ini upgrade head --sql
.\backend\.venv\Scripts\python.exe -m alembic -c backend/alembic.ini downgrade head:base --sql
```

**Developer-Verified Live Execution Results (`Phase 2D.3–2D.5`, Reported Manually by Developer):**
- `Phase 2D.3` (Database preflight): **COMPLETED**
- `Phase 2D.4` (Live migration `20261230_0001` `head`): **COMPLETED**
- `Phase 2D.5` (Live verification): **COMPLETED**
- **Verified Environment & Schema Counts:** PostgreSQL `17.12`, PostGIS `3.3.7` (`extensions` schema), Alembic current `20261230_0001 (head)`, SSL active, `SELECT 1` & spatial query passed; `14` application tables + `1` Alembic version table, `14` application primary keys, `34` FKs (including `fk_profiles_id_auth_users` verified against `auth.users`), `15` composite FKs, `13` unique constraints, `55` CHECK constraints, `32` explicit indexes (`7` GiST + `25` B-tree), `7` spatial columns (`SRID 4326`), `0` invalid indexes, `0` unvalidated constraints, RLS enabled on all `15` tables, zero unintended direct `SELECT`/`INSERT`/`UPDATE`/`DELETE` privileges for `anon`, `authenticated`, or `service_role`, and `70` automated tests passed in `7.36` seconds (`0` skipped, `1` existing `StarletteDeprecationWarning`).
- *(Distinction note: Offline SQL compilation and `69 passed, 1 skipped` offline pytest suite were directly executed in the Antigravity session; live database checks and `70 passed` opt-in run were manually executed and reported by the developer.)*
- Future proposed runtime/schema enhancements (such as a dedicated least-privilege runtime DB role, `narrow_road`, `needs_information`, or `needs_review` constraint updates) belong to later phases via new Alembic revisions.
