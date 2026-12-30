# GaonReach — Vehicle-Aware Routing Guide (Phase 4)

## 1. Vehicle Profile Configuration
Synthetic demonstration profiles live in `datasets/gis/synthetic/vehicle_profiles.json` (`is_demo_profile: true`, `configuration_source: "synthetic_demo_config"`):

| Vehicle Category | Display Name | Demo Clearance Width (m) | Supported Surfaces |
|---|---|---:|---|
| `two_wheeler` | Two-Wheeler | `1.2` | `paved`, `concrete`, `gravel`, `dirt`, `mixed` |
| `car` | Passenger Car | `2.3` | `paved`, `concrete`, `gravel`, `mixed` |
| `ambulance` | Emergency Ambulance | `2.5` | `paved`, `concrete`, `gravel`, `mixed` |
| `fire_truck` | Fire Tender | `3.5` | `paved`, `concrete`, `gravel` |

> **Disclaimer:** These thresholds are configurable hackathon demonstration values only—not official engineering standards or field-validated safety guarantees.

## 2. Routing Policies (`RoutingPolicy`)
- `shortest_distance`: Uses physical `length_m` only, respecting directionality and explicit/scenario closures. Does not claim vehicle suitability.
- `vehicle_aware`: Enforces vehicle clearance, supported surfaces, confirmed/scenario closures, obstructions, and unsuitable assessments; applies length-scaled condition/surface/freshness penalties; surfaces missing/uncertain evidence via `uncertainty_flags`.
- `evidence_strict`: Enforces all `vehicle_aware` constraints AND rejects segments with missing width/condition (`INSUFFICIENT_EVIDENCE`), stale evidence (`STALE_EVIDENCE`), or unresolved conflicts (`CONFLICTING_EVIDENCE`). Never silently falls back to `vehicle_aware`.

## 3. Hard Exclusions vs. Soft Penalties
- **Hard exclusions (`constraint_engine.py`)**: Evaluated *before* path search using structured `ReasonCode` values (`ROAD_CLOSED`, `VEHICLE_RESTRICTED`, `INSUFFICIENT_WIDTH`, `OBSTRUCTION_REPORTED`, `UNSUITABLE_SURFACE`, `INSUFFICIENT_EVIDENCE`, `STALE_EVIDENCE`, `CONFLICTING_EVIDENCE`, `SCENARIO_RESTRICTION`). Excluded segments cannot be bypassed by low cost.
- **Soft penalties (`edge_cost.py`)**: Distance-equivalent cost in metres, scaled linearly by `length_m / 100.0`:
  `total_cost = distance_m + condition_penalty_m + surface_penalty_m + uncertainty_penalty_m + freshness_penalty_m`.
  Since `total_cost >= distance_m`, Phase 3's geodesic A* heuristic remains strictly admissible.

## 4. Suitability Adapter & Member 3 Integration (`suitability_adapter.py`)
`normalize_suitability_assessments()` accepts both Phase 0 `VehicleSuitabilityAssessment` models and dict payloads, keeps `confidence` separate from suitability `status` (`suitable | caution | restricted | unsuitable | unknown`), detects multi-record conflicts (`has_conflict`), and computes freshness relative to `reference_time`. Missing assessments are **never** treated as verified suitability.

For standalone Phase 4 demos when Member 3 is absent, `MockSuitabilityProvider.from_file()` loads `datasets/gis/synthetic/suitability_assessments.json` (`is_mock: true`).

## 5. Python Usage Example (Member 2 Integration)
```python
from app.routing import RoutingEngine, RoutingPolicy

engine = RoutingEngine.from_dataset()

# Single vehicle-aware route
res = engine.vehicle_route(
    origin_node_id="N-001",
    destination_node_id="N-011",
    vehicle="ambulance",
    policy=RoutingPolicy.VEHICLE_AWARE,
    assessments=member3_assessments,  # optional list of VehicleSuitabilityAssessment
)

# Compare shortest reference vs vehicle-aware route
comparison = engine.compare_routes("N-001", "N-011", vehicle="ambulance")

# Compare all 4 vehicles
multi = engine.compare_vehicles("N-001", "N-011", assessments=member3_assessments)
```

## 6. Commands
```powershell
# Run CLI demonstration & export JSON
& "C:\volume d\hackethon\Gao\.venv-routing\Scripts\python.exe" -B -m backend.app.routing.demo_vehicle_routing --export

# Run full pytest suite
$env:PYTHONPATH = "C:\volume d\hackethon\Gao\GaonReach\backend"
& "C:\volume d\hackethon\Gao\.venv-routing\Scripts\python.exe" -B -m pytest backend/tests/routing -v -p no:cacheprovider
```
