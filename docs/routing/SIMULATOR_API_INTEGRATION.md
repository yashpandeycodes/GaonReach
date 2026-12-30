# GaonReach — Simulator API Integration Guide (Member 2)

## 1. Proposed Endpoint
`POST /api/v1/simulations/monsoon`

## 2. Python Integration Example
```python
from app.routing import MonsoonSimulator
from app.routing.exceptions import InvalidScenarioError, InvalidVehicleError, RoadSegmentNotFoundError, RoutingError
from app.routing.simulation import MonsoonSimulationRequest

# Initialize once at startup (stateless per-request execution)
simulator = MonsoonSimulator.from_dataset()

# Inside FastAPI route handler:
def run_monsoon_simulation(payload: MonsoonSimulationRequest):
    return simulator.simulate(
        village_id=payload.village_id,
        origin_node_id=payload.origin_node_id,
        destination_node_id=payload.destination_node_id,
        vehicle=payload.vehicle,
        scenario=payload.scenario,
        rainfall_intensity=payload.rainfall_intensity,
        policy=payload.policy,
        excluded_segment_ids=payload.excluded_segment_ids,
        custom_overrides=payload.custom_overrides,
        include_alternatives=payload.include_alternatives,
        include_handover=payload.include_handover,
        include_network_impact=payload.include_network_impact,
        max_alternatives=payload.max_alternatives,
        assessments=member3_assessments,  # optional live Member 3 feed
    )
```

## 3. Validation & Error Mapping
- `MonsoonSimulationRequest` (Pydantic v2) rejects `rainfall_intensity` outside `0..100` or NaN/Inf, duplicate `excluded_segment_ids`, and `max_alternatives > 5` with HTTP `422`.
- `InvalidScenarioError`, `InvalidVehicleError`, `RoadSegmentNotFoundError`, `RoutingError` → map to HTTP `400` / `404` using `.to_dict()`.
- All simulation calls are stateless and never mutate the shared `VillageRoadGraph`; concurrent FastAPI requests are isolated.
