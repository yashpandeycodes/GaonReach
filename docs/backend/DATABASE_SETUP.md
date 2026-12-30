# GaonReach — Database & PostGIS Setup Guide (`Phase 2B`)

> **Phase:** Phase 2B — PostgreSQL, PostGIS, and SQLAlchemy Async Infrastructure
> **Status:** Read-only connectivity verified; ORM models and Alembic migrations begin in Phases 2C–2D.

---

## 1. SQLAlchemy 2.x Async Architecture

GaonReach uses **SQLAlchemy 2.x** asynchronous APIs (`create_async_engine`, `AsyncEngine`, `AsyncSession`, `async_sessionmaker`) in `backend/app/database/`:
- [engine.py](file:///d:/GaonReach/backend/app/database/engine.py): Lazy `create_db_engine(settings)` factory plus `selector_loop_factory()` for Windows `psycopg` async compatibility.
- [session.py](file:///d:/GaonReach/backend/app/database/session.py): `create_session_factory(engine)`, `session_scope()`, and FastAPI dependency `get_db_session()`.
- [health.py](file:///d:/GaonReach/backend/app/database/health.py): Bounded `SELECT 1` probe (`check_database_connectivity`) and separate read-only PostGIS probe (`check_postgis_status`).
- [diagnostics.py](file:///d:/GaonReach/backend/app/database/diagnostics.py): CLI verification script (`python -m app.database.diagnostics`).

Each `create_app()` FastAPI instance owns one `AsyncEngine` and `async_sessionmaker` on `app.state` initialized during `lifespan` startup and disposed cleanly on `lifespan` shutdown. No connections are opened at module import time.

---

## 2. Psycopg 3 Driver & Windows Event Loop

- **Driver:** Native SQLAlchemy dialect `postgresql+psycopg://` backed by `psycopg[binary]` 3.x (no `psycopg2` or `asyncpg`).
- **Windows Event Loop Note:** `psycopg` 3 asynchronous mode requires `SelectorEventLoop` on Windows (`ProactorEventLoop` is unsupported).
  - CLI diagnostics set `WindowsSelectorEventLoopPolicy` automatically.
  - When launching Uvicorn on Windows without `--reload`, pass `--loop app.database.engine:selector_loop_factory` (or use `--reload`, which activates Uvicorn's subprocess selector loop):
    ```powershell
    .\backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --loop app.database.engine:selector_loop_factory
    ```

---

## 3. Supabase Session Pooler Strategy

- Connects via Supabase **Session pooler** (port `5432`) for persistent session-level compatibility with `psycopg` and SQLAlchemy connection pooling.
- **Conservative Pool Defaults (Free-tier friendly):**
  - `DB_POOL_SIZE=3`
  - `DB_MAX_OVERFLOW=2` (max 5 connections per worker process)
  - `DB_POOL_TIMEOUT=10` seconds
  - `DB_POOL_RECYCLE=900` seconds (15 minutes)
  - `pool_pre_ping=True`
  - `DB_CONNECT_TIMEOUT=10` seconds
  - `DB_HEALTH_TIMEOUT=5` seconds

---

## 4. SSL Certificate Configuration

- Place the Supabase root CA certificate locally at `backend/prod-ca-2021.crt` (gitignored).
- Configure `DATABASE_URL` in `backend/.env` with `sslmode=verify-full`:
  ```text
  DATABASE_URL=postgresql+psycopg://USER:PASSWORD@POOLER_HOST:5432/postgres?sslmode=verify-full&sslrootcert=D:/GaonReach/backend/prod-ca-2021.crt
  ```
- Never commit `backend/.env` or `backend/prod-ca-2021.crt`, and never downgrade `sslmode=verify-full`.

---

## 5. Environment Variable Descriptions

| Variable | Default | Description |
|---|---|---|
| `DATABASE_URL` | `None` | Optional runtime `postgresql+psycopg://` connection string (`SecretStr`) |
| `MIGRATION_DATABASE_URL` | `None` | Optional direct PostgreSQL URL reserved for Alembic migrations (Phase 2D) |
| `DB_POOL_SIZE` | `3` | Steady-state pooled connections per app instance (`1..20`) |
| `DB_MAX_OVERFLOW` | `2` | Burst overflow connections above `pool_size` (`0..20`) |
| `DB_POOL_TIMEOUT` | `10` | Seconds to wait for an available pooled connection (`1..60`) |
| `DB_POOL_RECYCLE` | `900` | Seconds before recycling idle connections (`60..7200`) |
| `DB_CONNECT_TIMEOUT` | `10` | TCP/SSL connection establishment timeout in seconds (`1..60`) |
| `DB_HEALTH_TIMEOUT` | `5` | Bounded timeout for `/api/v1/health` `SELECT 1` probe (`1..30`) |

---

## 6. Database Session Lifecycle

- Future route handlers inject `session: AsyncSession = Depends(get_db_session)`.
- Each HTTP request receives an isolated `AsyncSession` (`expire_on_commit=False`, `autoflush=False`).
- Unhandled exceptions trigger `await session.rollback()`; no automatic commit occurs; closing the context returns the connection to the pool.
- If `DATABASE_URL` is unconfigured, `get_db_session` raises `503 DATABASE_UNAVAILABLE`.

---

## 7. Read-Only Diagnostics

Run from `backend/` using the virtual environment:

```powershell
cd backend
.\.venv\Scripts\python.exe -m app.database.diagnostics
```

The command executes `SELECT 1`, verifies client-side TLS (`pgconn.ssl_in_use`), queries `pg_extension` (`postgis` in schema `extensions`), runs `extensions.PostGIS_Version()`, and evaluates `extensions.ST_AsText(extensions.ST_SetSRID(extensions.ST_MakePoint(85.8259, 20.2938), 4326))` without printing `DATABASE_URL` or credentials.

---

## 8. Troubleshooting

- **`Psycopg cannot use the 'ProactorEventLoop'`:** Start Uvicorn with `--loop app.database.engine:selector_loop_factory` or `--reload` on Windows.
- **`ssl_error`:** Confirm `backend/prod-ca-2021.crt` exists at the configured `sslrootcert` path and `sslmode=verify-full` matches the pooler hostname.
- **`timeout`:** Confirm outbound TCP port `5432` is permitted (network/sandbox) and Supabase project is active (not paused).
- **`database_status: "unconfigured"`:** `DATABASE_URL` is empty or unset in `backend/.env` and OS environment.

---

## 9. Future Migration Considerations (Phase 2D)

- Canonical migrations will live in `backend/migrations/` using **Alembic** and `MIGRATION_DATABASE_URL` (direct connection preferred over transaction poolers for DDL locks).
- Spatial columns will target PostGIS `extensions` schema (`EPSG:4326`). Do not use `Base.metadata.create_all()`.
