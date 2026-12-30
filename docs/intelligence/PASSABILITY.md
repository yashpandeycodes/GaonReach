# Phase 5: Vehicle-Specific Passability Engine (`passability/`)

## 1. Purpose

`RuleBasedPassabilityAssessor` estimates whether a road segment may be `suitable`, `restricted`, `unsuitable`, or `unknown` for a chosen vehicle category based on available evidence.

> **Core rule:** This is an informational assessment, **never** a guarantee of physical safety. Unknown, stale, or conflicting evidence can **never** produce a `suitable` result.

---

## 2. Configurable Vehicle Profiles (`profiles.py`)

Default profiles are conservative illustrative placeholders—**not** universal engineering standards. Vehicle sizes vary widely (for example, compact van ambulances vs large ICU ambulances), so every threshold can be overridden by injecting custom `VehicleProfile` objects.

| Vehicle Type | Default Min Width | Default Max Water Depth | Mud Sensitivity | Known Width Required for `suitable`? |
| --- | --- | --- | --- | --- |
| `foot` | `0.8 m` | `25 cm` | low | No |
| `two_wheeler` | `1.2 m` | `15 cm` | high | No |
| `auto_rickshaw` | `2.0 m` | `15 cm` | high | Yes |
| `car` | `2.6 m` | `20 cm` | moderate | Yes |
| `ambulance` | `3.0 m` | `20 cm` | high | Yes |
| `tractor` | `2.8 m` | `35 cm` | low | Yes |
| `truck` (large service/emergency) | `3.5 m` | `30 cm` | moderate | Yes |

---

## 3. Decision Rules & Separation of Evidence

Each `VehiclePassabilityResult` keeps:
- `evidence_used` — Raw/AI/verified facts considered.
- `missing_information` — Attributes that were unknown (e.g., width, water depth, field verification).
- `reasons` — Why the final decision was reached.
- `warnings` — Mandatory non-safety-guarantee disclaimer + stale/conflict warnings.
- `passability` — Final `suitable`, `restricted`, `unsuitable`, or `unknown` estimate.

Safety guards (most restrictive wins):
1. Obstruction (`has_obstruction=True` or high/critical obstruction) → `unsuitable` (else `restricted`).
2. Water depth exceeding threshold → `unsuitable`; unknown depth with waterlogging → `restricted`.
3. Width below minimum → `unsuitable`; narrow margin → `restricted`; missing width on wider vehicles → `unknown`.
4. High/critical mud on high-sensitivity vehicles → `unsuitable`; otherwise `restricted`.
5. Stale evidence (`> 24 h` or `STALE`), conflicting evidence, missing/uncertain conditions, or missing `normal` observation → **never `suitable`** (capped at `unknown` or worse).

---

## 4. Output Interface for Member 4 (Routing)

`export_segment_suitability(result)` returns a flat JSON-serializable dict:

```json
{
  "road_segment_id": "seg-42",
  "vehicle_type": "ambulance",
  "passability": "restricted",
  "status": "success",
  "confidence": 0.72,
  "reasons": ["..."],
  "warnings": ["..."],
  "requires_human_review": true,
  "assessed_at": "2026-12-30T14:30:00+00:00"
}
```

*Note:* Confirm final field names with Member 2 and Member 4 during integration. No routing, Dijkstra, A*, or map code lives here.

---

## 5. Limitations

- Thresholds are illustrative defaults and must be tuned to local fleet specifications.
- Cannot account for unmeasured factors (slope, bridge weight limits, hidden holes under water, sudden rainfall).

---

## 6. How to Run Tests

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests/intelligence -v
```
