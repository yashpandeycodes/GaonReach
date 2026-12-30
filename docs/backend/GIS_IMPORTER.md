# GaonReach — Deterministic GIS Dataset Importer (`Phase 2E.2`)

> **Phase Status:** `Phase 2E` — Completed & Verified Live (`Phase 2E.2` offline importer + developer-verified `Phase 2E.3` initial & repeat live executions against Supabase `V-001`).
> **Primary Mapping Specification:** [GIS_IMPORT_AUDIT.md](file:///D:/GaonReach/docs/backend/GIS_IMPORT_AUDIT.md) | **Live DB Verification:** [DATABASE_VERIFICATION.md](file:///D:/GaonReach/docs/backend/DATABASE_VERIFICATION.md)

---

## 1. Architecture (`database/seed/`)

The deterministic GIS importer reuses `Base.metadata`, ORM enums (`app.models.enums`), and database settings (`app.core.config.Settings`) without duplicating ORM definitions or importing Member 4's runtime Python modules:

- [__init__.py](file:///D:/GaonReach/database/seed/__init__.py): Bootstraps `backend/` onto `sys.path` cleanly when executed via `python -m database.seed` from `D:\GaonReach`.
- [errors.py](file:///D:/GaonReach/database/seed/errors.py): Sanitized exception hierarchy (`SourceLoadError`, `ChecksumVerificationError`, `SeedValidationError`, `PersistencePreflightError`, `PersistenceConflictError`).
- [manifest.json](file:///D:/GaonReach/database/seed/manifest.json): Version-controlled integrity manifest pinning commit `ae4857a64e33fb9689e419a3f16b66e6cece632e`, byte counts, full 64-character SHA-256 checksums, expected counts (`123` records), and identifier sets across the 7 allowlisted files (`dataset_metadata.json` verified as version metadata only).
- [source.py](file:///D:/GaonReach/database/seed/source.py):
  - **Default Pinned Git Loader (`load_from_pinned_git`):** Executes `git show ae4857a64e33fb9689e419a3f16b66e6cece632e:<rel_path>` via `subprocess.run(..., shell=False)` reading raw LF Git blob bytes without fetching, switching branches, or touching working-tree datasets.
  - **Post-Merge Local Directory Loader (`load_from_source_dir`):** Supports `--source-dir <path>`, rejects path traversal/symlinks, never recursively globs unapproved JSON/GeoJSON files, and emits explicit Windows CRLF vs. LF diagnostics if checked-out files differ in line endings.
- [validation.py](file:///D:/GaonReach/database/seed/validation.py): Strict offline structural, GeoJSON, `[longitude, latitude]` WGS84 coordinate-order, village bounding box, Vincenty ellipsoid geodesic (`0.01 m` endpoint tolerance), non-self-loop, nullable width, timezone-aware ISO 8601, enum, and FK reference validation before any database access.
- [mapping.py](file:///D:/GaonReach/database/seed/mapping.py): Deterministic UUIDv5 identity generator, UTC timestamp conversion, `India -> IN` country mapping, `geoalchemy2.WKTElement(..., srid=4326)` spatial encoding, special observation handling (`OBS-001` `simulated_verified`; `OBS-008`/`OBS-009` `unverified` + `evidence_metadata.freshness_status="stale"` + historical UTC timestamps), and column parity checks against `Base.metadata`.
- [persistence.py](file:///D:/GaonReach/database/seed/persistence.py): Short-lived synchronous `psycopg` 3 engine (`NullPool`) bound strictly to `DATABASE_URL` (never falls back to `MIGRATION_DATABASE_URL`), Supabase project-target and `sslmode=verify-full` URL validation, preflight checks (`ssl_in_use`, `current_database()='postgres'`, `current_schema()='public'`, `auth.users` presence, Alembic `20261230_0001`, PostGIS `extensions`, `SELECT/INSERT` privileges, transaction advisory lock), exact `extensions.ST_OrderingEquals` + `ST_SRID` geometry verification, `sqlalchemy.null()` handling for SQL `NULL` `JSONB` columns, conservative insert-or-skip idempotency, operational/non-synthetic data protection, single atomic transaction across the 7 authorized tables only, post-insert verification, and full rollback on failure.
- [gis_importer.py](file:///D:/GaonReach/database/seed/gis_importer.py) & [__main__.py](file:///D:/GaonReach/database/seed/__main__.py): CLI defaulting to offline `--dry-run` with explicit `--apply --confirm V-001` guard and optional `--json` summary.

---

## 2. Deterministic UUIDv5 Strategy

- Namespace: `GAONREACH_SEED_UUID_NAMESPACE = uuid.uuid5(uuid.NAMESPACE_URL, "https://gaonreach.local/seed/baseline/v1")`
- Canonical key format: `f"{village_code} / {entity_type} / {external_code}"`
  - Examples: `V-001 / village / V-001`, `V-001 / road_node / N-001`, `V-001 / road_segment / R-001`, `V-001 / observation / OBS-001`.
- Guarantees identical UUIDs across repeated runs, zero collisions across entity types or future villages (`V-002`), and immediate conflict abort if an existing row shares a natural code with a different UUID.

---

## 3. Provenance, Special Observations & Scenario Isolation

- All `123` baseline records retain `provenance="synthetic"`, `is_synthetic=True`, and original external identifiers (`V-001`, `N-001`..`N-034`, `R-001`..`R-048`, `F-001`..`F-008`, `L-001`..`L-010`, `H-001`..`H-012`, `OBS-001`..`OBS-010`).
- `OBS-001` retains `verification_status="simulated_verified"` (never `"confirmed"`).
- `OBS-008` (`2026-11-15T04:30:00Z`) and `OBS-009` (`2026-11-10T04:00:00Z`) map `verification_state="stale"` to `verification_status="unverified"` while preserving `"raw_verification_state": "stale"` and `"freshness_status": "stale"` in `evidence_metadata`.
- Five `roads.geojson` segments with `condition="unknown"` remain `baseline_condition="unknown"`.
- Scenario definitions (`SC-001`..`SC-005`), `simulation_history`, `route_history`, `profiles`, `reports`, `report_media`, `ai_analyses`, and `verifications` are **never** seeded by this importer.

---

## 4. Windows PowerShell Execution Commands

```powershell
# Default offline dry-run validation (no DB connection, no .env load)
.\backend\.venv\Scripts\python.exe -m database.seed
.\backend\.venv\Scripts\python.exe -m database.seed --dry-run

# Machine-readable JSON summary (offline)
.\backend\.venv\Scripts\python.exe -m database.seed --dry-run --json

# Post-merge explicit local directory validation (offline dry-run)
.\backend\.venv\Scripts\python.exe -m database.seed --dry-run --source-dir datasets\gis\synthetic

# Developer-verified Phase 2E.3 live database import (apply mode)
.\backend\.venv\Scripts\python.exe -m database.seed --apply --confirm V-001
```

---

## 5. Developer-Verified Live Import Summary (`Phase 2E.3`)

- **Run 1 (`--apply --confirm V-001`):** `Planned=123`, `Inserted=123`, `Skipped=0`, `Conflicted=0`, `status=committed`, `SSL active=YES`, `exit=0`.
- **Run 2 (Idempotency Check):** `Planned=123`, `Inserted=0`, `Skipped=123`, `Conflicted=0`, `Database writes performed=NO`, `status=committed`, `exit=0`, plus manual SQL record-count verification passed.

---

## 6. Idempotency, Failure Handling & Future Dataset Versions

- **Insert-or-skip:** Missing baseline records insert; identical synthetic baseline records skip cleanly without altering `created_at`/`updated_at`; non-synthetic rows, `confirmed`/`rejected` rows, confirmed road closures, UUID mismatches, or modified synthetic content raise `PersistenceConflictError` and roll back the entire transaction.
- **Future dataset updates:** When Member 4 updates baseline datasets in a later milestone, compute new verified SHA-256 checksums, update `manifest.json` pinned commit/version metadata cleanly, and re-verify offline dry-run before applying.
