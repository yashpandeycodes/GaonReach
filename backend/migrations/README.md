# GaonReach Canonical Database Migrations (`backend/migrations/`)

Single canonical Alembic migration history owned by **Member 2 (Backend, Database & Integration Lead)**.

## Usage (from repository root `D:\GaonReach`)

Verify current head & history offline:
```powershell
.\backend\.venv\Scripts\python.exe -m alembic -c backend/alembic.ini heads
.\backend\.venv\Scripts\python.exe -m alembic -c backend/alembic.ini history --verbose
```

Generate offline SQL without database credentials or live connections:
```powershell
.\backend\.venv\Scripts\python.exe -m alembic -c backend/alembic.ini upgrade head --sql
.\backend\.venv\Scripts\python.exe -m alembic -c backend/alembic.ini downgrade head:base --sql
```

Live execution (Phase 2D.3+, requires verified `MIGRATION_DATABASE_URL` in environment or `backend/.env`):
```powershell
.\backend\.venv\Scripts\python.exe -m alembic -c backend/alembic.ini upgrade head
```

**Never** store credentials in `alembic.ini`, never fall back to `DATABASE_URL`, and never run autogenerate against Supabase-managed `auth`, `storage`, `extensions`, `realtime`, or `vault` schemas.
