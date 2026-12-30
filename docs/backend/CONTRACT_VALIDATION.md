# GaonReach — Contract Validation Report (`CONTRACT_VALIDATION.md`)

> **Technical Validation Status:** **Passed** (`0.1.0` contracts validated offline on `2026-12-30`; cross-team approval from Members 1, 3, and 4 remains pending).
>
> **Observed Validation Results:**
> - `validate_contracts.py`: `Contract validation passed: OpenAPI 3.1.0 (23 paths, 24 operations), 20 JSON schemas, 26 examples.`
> - `pytest backend\tests\integration\test_contracts.py -v`: `15 passed in 5.51s` (0 failed, 0 skipped; tests static schema/OpenAPI contracts, not live runtime HTTP authorization)
> - `pip check`: `No broken requirements found.`

---

## 1. Validation Architecture

Contract validation runs completely offline inside `backend/.venv/` (`Python 3.13.6`) with zero live database or network dependencies:

1. **Structural OpenAPI 3.1.0 Validation:** `contracts/scripts/validate_contracts.py` loads `contracts/openapi.yaml` via `PyYAML` and `openapi-spec-validator` (`base_uri` local resolution), verifying OpenAPI `3.1.0` compliance, unique `operationId`s, required baseline endpoints, path parameter declarations, and security declarations on protected endpoints.
2. **JSON Schema Draft 2020-12 & Local `$ref` Resolution:** All 20 schemas under `contracts/schemas/` are checked via `Draft202012Validator.check_schema` and loaded into a local `referencing.Registry`.
3. **Strict Format & Example Validation:** Every JSON fixture in `contracts/examples/` is mapped in `contracts/examples/manifest.json` and validated with `FormatChecker` enforcing RFC 3339 `date-time` (via `rfc3339-validator`) and RFC 4122 `uuid`.
4. **Negative & Boundary Pytest Suite:** `backend/tests/integration/test_contracts.py` asserts rejection of invalid coordinates, invalid vehicle categories, non-positive road lengths, out-of-range confidence values, timezone-less timestamps, missing identifiers, and tampered simulation provenance, plus acceptance of unknown/null evidence.

---

## 2. Commands

```powershell
.\backend\.venv\Scripts\python.exe contracts\scripts\validate_contracts.py
.\backend\.venv\Scripts\python.exe -m pytest backend\tests\integration\test_contracts.py -v
.\backend\.venv\Scripts\python.exe -m pip check
```
