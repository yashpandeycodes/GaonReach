# GaonReach — Authentication, Profile Provisioning & Authorization (`Phase 3`)

> **Implementation Status:** **Phase 3 Implemented & Verified Offline** (`148 passed, 6 skipped` offline integration suite; **live Supabase end-to-end authentication testing awaits developer execution**).
> **Endpoint Added:** `GET /api/v1/users/me` (`operationId: getCurrentUser`) matching [contracts/openapi.yaml](file:///D:/GaonReach/contracts/openapi.yaml) and [contracts/schemas/auth.schema.json](file:///D:/GaonReach/contracts/schemas/auth.schema.json).

---

## 1. Architecture & Trust Boundaries

1. **Identity Provider (`Supabase Auth`):** Member 1 authenticates users client-side via Supabase email/password login/signup and sends `Authorization: Bearer <access_token>` to FastAPI.
2. **Server-Side Token Verification ([supabase_auth.py](file:///D:/GaonReach/backend/app/integrations/supabase_auth.py)):**
   - Managed application-scoped `httpx.AsyncClient` lifecycle tied to FastAPI `lifespan` (`verify=True`, `follow_redirects=False`, bounded `AUTH_REQUEST_TIMEOUT` = `5.0s`).
   - Verifies every token remotely against `GET {SUPABASE_URL}/auth/v1/user` using ONLY `apikey: <SUPABASE_PUBLISHABLE_KEY>` and `Authorization: Bearer <token>`.
   - **Never** trusts unverified JWT payloads, query-string tokens, mock headers (`X-User-ID`, `X-Role`, `X-Admin`), or `user_metadata` role/privilege claims.
   - Rejects anonymous sessions (`is_anonymous=true` / `role="anon"`) and unconfirmed emails (`AUTH_REQUIRE_CONFIRMED_EMAIL=true`).
3. **Authoritative Application Authorization ([profile.py](file:///D:/GaonReach/backend/app/repositories/profile.py), [auth.py service](file:///D:/GaonReach/backend/app/services/auth.py), [auth.py dependency](file:///D:/GaonReach/backend/app/api/dependencies/auth.py)):**
   - Remote HTTP verification always completes **before** acquiring a database connection (`session_scope`).
   - `Profile.id` matches `auth.users.id` UUID exactly (`fk_profiles_id_auth_users`).
   - First verified request triggers `INSERT INTO public.profiles ... ON CONFLICT (id) DO NOTHING RETURNING id`, defaulting strictly to `role='citizen'`, `status='active'`, `village_id=NULL`, with sanitized `display_name` (control chars removed, max `120` chars, never exposes emails).
   - Existing `citizen`, `emergency_responder`, `administrator`, or `suspended` profiles are **never** overwritten or reactivated.

---

## 2. Canonical Role Model & Account Statuses

- **Roles (`UserRole`):**
  - `citizen` — public village access, report submission/media uploads, own reports.
  - `emergency_responder` — emergency routing, vehicle reachability, handover points, residential access, simulations.
  - `administrator` — administrative verification, analytics, record management.
  - Role checks are **explicit and deny-by-default** (`require_roles(...)`): `administrator` does **not** implicitly inherit `citizen`-only or `emergency_responder`-only dependencies unless listed explicitly.
- **Statuses (`ProfileStatus`):**
  - `active` — allowed on `GET /api/v1/users/me` and authorized business dependencies (`get_current_active_user` / `require_*`).
  - `pending` — `GET /api/v1/users/me` returns `status: "pending"` (`200`), while `get_current_active_user` and role dependencies deny with `403 FORBIDDEN`.
  - `suspended` — denied on **both** `GET /api/v1/users/me` and all protected endpoints (`403 FORBIDDEN`).
  - Any unknown role or status fails closed (`403 FORBIDDEN`).

---

## 3. Canonical `GET /api/v1/users/me` Contract

- **Headers:** `Authorization: Bearer <access_token>` (required; response sets `Cache-Control: no-store`, `Pragma: no-cache`).
- **200 OK (`contracts/schemas/auth.schema.json`):**
  ```json
  {
    "data": {
      "user_id": "2c8d8b74-3a91-4d49-8c3e-6b4e92b5f101",
      "display_name": "Asha Devi",
      "role": "citizen",
      "village_id": null,
      "status": "active",
      "created_at": "2026-12-30T05:30:00Z"
    },
    "meta": {
      "request_id": "req-auth-me-001",
      "timestamp": "2026-12-30T10:00:00Z"
    }
  }
  ```
- **Note on `village_id`:** Serializes the external village identifier (`Village.village_code`, e.g. `"V-001"` or `null`), resolved via `LEFT OUTER JOIN public.villages`, never the internal `villages.id` UUID.

---

## 4. Error Mappings (Aligned with `errors.schema.json`)

| Condition | HTTP | Canonical `ErrorCode` | Notes |
|---|---:|---|---|
| Missing/empty/duplicate `Authorization`, unsupported scheme, malformed/oversized token | `401` | `UNAUTHENTICATED` | `WWW-Authenticate: Bearer` |
| Invalid, expired, revoked, unconfirmed, or anonymous Supabase token | `401` | `UNAUTHENTICATED` | `WWW-Authenticate: Bearer` |
| Suspended account, pending account (on active route), insufficient role | `403` | `FORBIDDEN` | — |
| Upstream Supabase Auth `429` rate limit | `429` | `RATE_LIMITED` | — |
| Missing `SUPABASE_URL`/`SUPABASE_PUBLISHABLE_KEY`, bad `apikey`, timeout, upstream `5xx`, malformed upstream payload, or DB unavailable | `503` | `DATABASE_UNAVAILABLE` | Contract `errors.schema.json` `0.1.0` preserves existing enum (propose `AUTH_SERVICE_UNAVAILABLE` in a future `0.2.0` minor contract revision if desired) |

---

## 5. Configuration & Protected Credentials

- Required for live auth endpoints: `SUPABASE_URL` (`https://*.supabase.co` or `https://*.supabase.com` bare origin) and `SUPABASE_PUBLISHABLE_KEY`.
- Optional policy settings: `AUTH_REQUEST_TIMEOUT` (`5.0s`), `AUTH_REQUIRE_CONFIRMED_EMAIL` (`true`), `AUTH_MAX_TOKEN_LENGTH` (`8192`).
- **Not required for Phase 3 Auth:** `SUPABASE_SECRET_KEY` and `MIGRATION_DATABASE_URL`.
- Offline app startup and `GET /api/v1/health` remain functional with unconfigured auth credentials.

---

## 6. Database Least-Privilege Design (Deployment Security Plan — Not Yet Applied)

Phase 2/3 development connects as the Supabase schema-owner role (`DATABASE_URL`), which **bypasses PostgreSQL RLS**. Passing queries under the owner role do **not** establish least-privilege row isolation for runtime application connections.

Before production deployment (separate Alembic/DBA review phase — **do NOT execute automatically**):
1. **Separate Roles:** Retain owner/`postgres` role strictly for offline-reviewed `MIGRATION_DATABASE_URL` migrations; create a dedicated `gaonreach_api_runtime` role (`NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS LOGIN`) for `DATABASE_URL`.
2. **Minimum Phase 3 Runtime Grants for `gaonreach_api_runtime`:**
   - `USAGE` on `public` and `extensions`
   - `SELECT, INSERT` on `public.profiles`
   - `SELECT` on `public.villages` (for `village_code` join resolution)
   - Zero grants on `public.alembic_version`, `anon`, `authenticated`, or `service_role`.
3. **Controlled Role Assignment (Admin/Responder Provisioning):**
   - Public signup always creates `role = 'citizen'`.
   - Assigning `emergency_responder` or `administrator` for controlled testing or pilot onboarding requires an explicit out-of-band DBA/trusted admin operation (`UPDATE public.profiles SET role = 'emergency_responder', village_id = (SELECT id FROM public.villages WHERE village_code = 'V-001') WHERE id = '<supabase_user_uuid>';`).

---

## 7. Manual Live Verification Guide (Developer Execution)

1. In **Supabase Dashboard -> Authentication -> Providers -> Email**, verify Email provider is enabled and **Confirm email** is enabled.
2. Create a dedicated test user in Supabase Auth (and confirm its email), ensuring `SUPABASE_URL` and `SUPABASE_PUBLISHABLE_KEY` are set in local `backend/.env`.
3. Start FastAPI locally (`D:\GaonReach`):
   ```powershell
   .\backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload --port 8000
   ```
4. Run the interactive verification helper from a second PowerShell terminal:
   ```powershell
   .\backend\.venv\Scripts\python.exe backend\scripts\verify_auth_manual.py --execute
   ```
   *(Enter the confirmed test account email and hidden password when prompted; verify `health=200`, unauthenticated `/users/me=401`, invalid token `/users/me=401`, 1st & 2nd `/users/me=200` with identical `user_id` and `role="citizen"`.)*

---

## 8. Frontend Integration Guide (Member 1)

- Use `@supabase/supabase-js` with public env vars (`NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY`).
- After login, obtain `session.access_token` and set `Authorization: Bearer <access_token>` in `src/services/api-client.ts`.
- Fetch authoritative role/status from `GET /api/v1/users/me` (`response.data.data`):
  - Returned shape: `{ user_id, display_name, role, village_id, status, created_at }` inside `{ data, meta }`.
  - Remove mock role-switcher reliance in live mode; handle `401` (`UNAUTHENTICATED`) by signing out/re-authenticating and `403` (`FORBIDDEN`) by displaying a restricted-access message.
