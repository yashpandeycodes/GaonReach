# GaonReach Deterministic GIS Baseline Importer (`database/seed/`)

Owned exclusively by **Member 2 (Backend, Database & Integration Lead)**.

## Offline Validation (Default — Zero Database Access)

Run from repository root `D:\GaonReach` in Windows PowerShell 5.1:

```powershell
.\backend\.venv\Scripts\python.exe -m database.seed --dry-run
.\backend\.venv\Scripts\python.exe -m database.seed --dry-run --json
```

By default, source data is read from pinned Git commit `ae4857a64e33fb9689e419a3f16b66e6cece632e` (`git show` raw LF bytes, verified against `database/seed/manifest.json` SHA-256 checksums).

## Post-Merge Local Directory Mode

Once `datasets/gis/synthetic/` is merged into the active branch, you may pass `--source-dir`:

```powershell
.\backend\.venv\Scripts\python.exe -m database.seed --dry-run --source-dir datasets\gis\synthetic
```

> **Windows CRLF Note:** Checksum verification checks raw LF Git blob bytes. If a local Git checkout converted JSON files to CRLF, `source.py` prints a clear `Windows CRLF` diagnostic rather than silently accepting modified bytes.

## Live Database Execution (`Phase 2E.3+` Explicit Opt-In Only)

Live execution requires both `--apply` and exact confirmation `--confirm V-001`, connects strictly using `DATABASE_URL` (`NullPool`, `sslmode=verify-full`, never `MIGRATION_DATABASE_URL`), runs database/Alembic/PostGIS/SSL preflight checks, executes all 7 tables inside one atomic transaction with insert-or-skip idempotency, and protects all operational/non-synthetic data.

```powershell
.\backend\.venv\Scripts\python.exe -m database.seed --apply --confirm V-001
```
