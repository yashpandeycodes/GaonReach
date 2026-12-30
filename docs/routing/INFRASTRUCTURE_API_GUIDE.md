# Phase 7 API Integration Guide

## Ownership and implementation status

The analysis engine and typed Pydantic result models are implemented in
`backend/app/routing/infrastructure/`. FastAPI route registration, HTTP status
mapping, authentication, and database access remain Member 2 responsibilities.
No API or shared-contract files were changed for Phase 7.

## Recommended endpoint

Member 2 can expose a request-scoped endpoint such as:

```text
POST /api/v1/routing/infrastructure/analyze
```

Validate the requested village against the loaded graph, then call
`InfrastructureEngine.analyse_village(...)` with `origin_node_id`, `vehicle`,
`scenario`, and `policy`. Return the serialized
`VillageInfrastructureSummary` (`model_dump(mode="json")`). The request/result
models exported from `app.routing.infrastructure` provide a starting contract;
the endpoint should reject unsupported villages, vehicles, scenarios, and
node IDs rather than falling back to the pilot defaults.

Useful focused operations can map to:

| Operation | Engine method | Important inputs |
|---|---|---|
| Structural bridges and road dependency | `find_structural_bridges()`, `calculate_edge_centrality()` | Graph |
| Junction vulnerability | `find_critical_junctions()` | Origin, optional vehicle and scenario |
| Road failure | `analyse_segment_failure()` | Segment ID, origin, vehicle, scenario |
| Redundancy | `analyse_redundancy()` | Optional vehicle, scenario |
| Priority ranking | `rank_critical_roads()` | Origin, vehicle, scenario, optional limit |
| Restoration what-if | `simulate_road_restoration()` | Restricted segment, origin, vehicle, scenario |
| Pair restoration analysis | `analyse_restoration_pairs()` | Origin, vehicle, scenario; hard-bounded search |

Use the existing domain exceptions for consistent transport mapping:

- `RoutingError` and subclasses: convert `code`, `message`, and safe `details`
  using the established API error envelope.
- Unknown segment/node IDs should map to the existing not-found convention.
- Invalid/missing scenarios and invalid analysis input should map to the
  existing validation convention.
- Do not catch arbitrary exceptions as a success-shaped response.

## Scenario and live-data handling

Build the graph and engine from the current authoritative data snapshot.
Pass Member 3 `VehicleSuitabilityAssessment` records into
`InfrastructureEngine.from_network_data(...)` where available. Do not assume
missing suitability evidence means verified passability. The engine is
non-mutating; never persist its simulated road overrides back to live segment
records.

Restoration only removes a simulated closure in the request-local overlay. A
confirmed baseline closure is not eligible for hypothetical restoration.
Pair-search limits are capped at 12 candidate roads and 66 combinations; expose
the returned `search_complete`/`search_coverage` fields to callers.

## Response interpretation

`VillageInfrastructureSummary` includes the vehicle/scenario, a simulation
flag, counts and accessibility percentages, ranked roads, critical junctions,
restoration candidates, inspection suggestions, and limitations. A
`SegmentFailureResult` contains the separate newly-isolated residential IDs
and newly-inaccessible facility IDs, as well as detour measures and
alternative-connection status.

The default pilot analysis uses synthetic records. Preserve `is_simulation`,
`is_simulated`, and limitation fields through transport and display. Do not
present priority classes as repair orders or accessibility percentages as
population coverage.

For UI layer properties and symbology, see
[INFRASTRUCTURE_UI_GUIDE.md](./INFRASTRUCTURE_UI_GUIDE.md). For method details
and CLI examples, see [INFRASTRUCTURE_ENGINE_GUIDE.md](./INFRASTRUCTURE_ENGINE_GUIDE.md).
