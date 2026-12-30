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
| `reports.service.ts` | `GET /POST /api/v1/reports`, `POST /api/v1/reports/media` | 2-step media upload + `submitReport` connected in `/reports` |
| `verification.service.ts` | `POST /api/v1/reports/{id}/verify` | `verifyReport` connected in `/verification` (`approved → confirmed`, `rejected → rejected`, `needs_info → disputed`) |
| `villages.service.ts` | `GET /api/v1/villages/*` | Ready; UI uses canonical `V-001` JSON fixtures |
| `analytics.service.ts` | `GET /api/v1/villages/{id}/analytics`, `/bottlenecks` | Ready; UI aggregates local datasets |
| `simulations.service.ts` | `GET /api/v1/simulations/scenarios`, `POST /api/v1/simulations/monsoon` | Ready; UI runs deterministic `0–100` demo simulation |

## Phase 4A Alignment Status
1. **Vehicle enum:** Frontend `"truck"` (**Fire Tender**) now maps bidirectionally to canonical `"fire_truck"`, matching `vehicle_profiles.json` and `ENUMS.md`.
2. **Two-step report media upload:** In live mode (`!isMockMode()`), `citizen-reports-workspace.tsx` uploads the selected photo via `POST /api/v1/reports/media` first and passes `photo_media_id` to `POST /api/v1/reports`.
3. **Monsoon synthetic severity:** Slider operates directly on a genuine `0–100` synthetic severity scale (no `mm/hr` units or conversions). Live mode continues to select discrete backend scenario presets via `GET /api/v1/simulations/scenarios`.
4. **Verification compatibility:** All verification decisions map cleanly to canonical backend enums (`confirmed`, `rejected`, `disputed`).

## Remaining Before Full Live Cutover
- Install `@supabase/supabase-js`, add `NEXT_PUBLIC_SUPABASE_URL` / `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY`, and attach the Bearer JWT in `api-client.ts` once Member 2 enables `GET /api/v1/users/me`.
- Flip `NEXT_PUBLIC_USE_MOCK_DATA=false` after Member 2 implements the domain FastAPI endpoints.
