# GaonReach — Backend Local Development Guide

> **Current Phase:** Phase 8 + 9 — Final Backend Implementation Complete (`24 / 24` OpenAPI operations, `0.1.0`)
> **Shell:** Windows PowerShell 5.1 (do not use `&&`; separate sequential commands with `;`).

---

## 1. Python Runtime & Virtual Environment

- **Required Python Version:** `3.13.6` (do not use Python `3.15` or global site-packages).
- **Canonical Virtual Environment:** `backend/.venv/`
- **Verify Interpreter:**
  ```powershell
  .\backend\.venv\Scripts\python.exe --version
  .\backend\.venv\Scripts\python.exe -m pip --version
  ```

---

## 2. Dependency Installation

Runtime dependencies live in [requirements.txt](file:///d:/GaonReach/backend/requirements.txt); development, testing, and contract-validation dependencies live in [requirements-dev.txt](file:///d:/GaonReach/backend/requirements-dev.txt).

```powershell
.\backend\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
.\backend\.venv\Scripts\python.exe -m pip check
```

---

## 3. Environment Configuration

- Copy [backend/.env.example](file:///d:/GaonReach/backend/.env.example) to `backend/.env` for local overrides (optional in Phase 1; the server boots with safe development defaults without database or Supabase credentials).
- Never commit `backend/.env` or real secrets.
- OS environment variables always take precedence over `backend/.env`.
- Production mode (`APP_ENV=production`) forbids `DEBUG=true`.

---

## 4. Starting the Development Server

From `D:\GaonReach\backend`:

```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Or from the repository root (`D:\GaonReach`):

```powershell
.\backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload --port 8000
```

*(Note: When running Uvicorn on Windows without `--reload`, pass `--loop app.database.engine:selector_loop_factory` so `psycopg` 3 async receives a `SelectorEventLoop`.)*

---

## 5. Key Local URLs (Phase 1)

- **Health Endpoint:** `http://127.0.0.1:8000/api/v1/health`
- **Swagger UI:** `http://127.0.0.1:8000/docs`
- **ReDoc UI:** `http://127.0.0.1:8000/redoc`
- **Runtime OpenAPI JSON:** `http://127.0.0.1:8000/openapi.json`

---

## 6. Automated Testing & Contract Validation

From `D:\GaonReach`:

```powershell
.\backend\.venv\Scripts\python.exe -m pytest backend\tests\integration -v
.\backend\.venv\Scripts\python.exe contracts\scripts\validate_contracts.py
.\backend\.venv\Scripts\python.exe -m pip check
```

---

## 7. Common Troubleshooting

- **`py -3.13` not found:** Invoke `.\backend\.venv\Scripts\python.exe` directly rather than `py`.
- **`ModuleNotFoundError: No module named 'app'`:** Run Uvicorn from `backend/` or pass `--app-dir backend`.
- **PowerShell `&&` parser error:** PowerShell 5.1 does not support `&&`; use `;` between commands.
- **Port `8000` already in use:** Run Uvicorn with `--port 8001` (or another free port).

---

## 8. Current Implementation Scope (Phases 3–9)

- **System & Auth:** `GET /api/v1/health`, `GET /api/v1/users/me`
- **Village & GIS APIs (Phase 4):** `GET /api/v1/villages`, `/{id}`, `/{id}/nodes`, `/{id}/roads`, `/{id}/facilities`, `/{id}/landmarks`, `/{id}/residential-access` (privileged), `/{id}/observations`
- **Reporting & Media (Phase 5):** `POST /api/v1/reports/media`, `POST /api/v1/reports`, `GET /api/v1/reports`, `GET /api/v1/reports/{id}`
- **AI Intelligence (Phase 6 — adapters ready, awaiting `app.intelligence` merge):** `POST /api/v1/ai/vision`, `POST /api/v1/ai/voice`, `POST /api/v1/ai/passability`
- **Routing & Monsoon Simulation (Phase 7 — adapters ready, awaiting `app.routing` & scenarios merge):** `POST /api/v1/routes/calculate`, `POST /api/v1/routes/handover`, `GET /api/v1/simulations/scenarios`, `POST /api/v1/simulations/monsoon`
- **Verification & Analytics (Phase 8):** `POST /api/v1/reports/{id}/verify` (admin only), `GET /api/v1/villages/{id}/bottlenecks`, `GET /api/v1/villages/{id}/analytics` (admin only, both awaiting `app.routing.infrastructure`)
- **Guides:** See [BACKEND_API_HANDOVER.md](file:///d:/GaonReach/docs/backend/BACKEND_API_HANDOVER.md), [AUTHENTICATION.md](file:///d:/GaonReach/docs/backend/AUTHENTICATION.md), [VILLAGE_REPORTS_API.md](file:///d:/GaonReach/docs/backend/VILLAGE_REPORTS_API.md), and [AI_ROUTING_INTEGRATION.md](file:///d:/GaonReach/docs/backend/AI_ROUTING_INTEGRATION.md).
