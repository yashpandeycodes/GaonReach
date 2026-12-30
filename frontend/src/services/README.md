# GaonReach Frontend — API Service Integration Guide

All backend communication is isolated under `src/services/` and gated by `isMockMode()` (`NEXT_PUBLIC_USE_MOCK_DATA !== "false"`).

## Core Files
- `src/services/api-client.ts` — Central Axios client, `unwrapEnvelope<T>()` (`{ data, meta }`), and `normalizeApiError()` (`{ error: { code, message, details }, meta }`).
- `src/lib/contracts/enums.ts` — Canonical backend enums aligned with `origin/feature/backend` (`e71c479`) and bidirectional mappers.
- `src/lib/contracts/types.ts` — Canonical request/response DTO interfaces.
- `src/lib/contracts/adapters.ts` — Explicit DTO → UI adapters (preserves `estimated_duration_s: null` as `etaMinutes: null`).

## Domain Services
| Service | Endpoints | UI Status |
|---|---|---|
| `routes.service.ts` | `POST /api/v1/routes/calculate` | Connected in `/emergency` |
| `reports.service.ts` | `GET /POST /api/v1/reports`, `POST /api/v1/reports/media` | `submitReport` connected in `/reports` |
| `verification.service.ts` | `POST /api/v1/reports/{id}/verify` | `verifyReport` connected in `/verification` |
| `villages.service.ts` | `GET /api/v1/villages/*` | Ready; UI uses canonical `V-001` JSON fixtures |
| `analytics.service.ts` | `GET /api/v1/villages/{id}/analytics`, `/bottlenecks` | Ready; UI aggregates local datasets |
| `simulations.service.ts` | `GET /api/v1/simulations/scenarios`, `POST /api/v1/simulations/monsoon` | Ready; UI runs deterministic demo simulation |

## Pending Team Decisions
1. **Vehicle enum:** Frontend `"truck"` (*Heavy / Relief Vehicle*) is intentionally kept **unresolved** in `toCanonicalVehicle()` — never silently mapped to `fire_truck` until Member 2 & Member 4 confirm.
2. **Verification `needs_info`:** Currently maps to canonical `disputed`; confirm whether a dedicated workflow state will be added.
3. **Auth:** Attach Supabase Bearer JWT in the request interceptor of `api-client.ts` once auth is wired (`NEXT_PUBLIC_SUPABASE_URL` + `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` only).
