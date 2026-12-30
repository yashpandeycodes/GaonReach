# Phase 7 Infrastructure Vulnerability Engine

## Purpose and boundaries

`backend/app/routing/infrastructure/` provides graph-based, vehicle- and
scenario-aware decision support for road failures, junction failures,
redundancy, and hypothetical restoration. It has no FastAPI, database, or
frontend dependency. It reuses the established vehicle constraint and
simulation-overlay logic so confirmed closures, vehicle rules, and scenario
overlays match routing behavior.

The pilot data is synthetic. Priorities are for human inspection planning, not
repair orders, safety certification, population estimates, or traffic counts.
The source `VillageRoadGraph` is never modified: analyses use a physical
undirected `MultiGraph` or request-local filtered graph views.

## Constructing the engine

```python
from app.routing.infrastructure import InfrastructureEngine

engine = InfrastructureEngine.from_dataset()
```

For in-memory integrations, use `InfrastructureEngine.from_network_data(...)`
with a `VillageRoadGraph` and optional facility/residential FeatureCollections,
scenario directory, and Member 3 suitability assessments.

## Analysis methods

```python
bridges = engine.find_structural_bridges()
centrality = engine.calculate_edge_centrality()
junctions = engine.find_critical_junctions(
    origin_node_id="N-001", vehicle="ambulance", scenario="heavy_rain"
)
failure = engine.analyse_segment_failure(
    "R-007", origin_node_id="N-001", vehicle="ambulance", scenario="normal"
)
redundancy = engine.analyse_redundancy(vehicle="ambulance", scenario="normal")
priorities = engine.rank_critical_roads(
    origin_node_id="N-001", vehicle="ambulance", scenario="normal"
)
summary = engine.analyse_village(
    origin_node_id="N-001", vehicle="ambulance", scenario="heavy_rain"
)
health_access = engine.analyse_health_access(
    vehicle="ambulance", scenario="heavy_rain"
)
```

`find_structural_bridges()` deduplicates the paired directed edges representing
one physical road and preserves parallel roads. Its `is_graph_bridge` result
means the segment is a graph-theoretic bridge; `is_physical_bridge` separately
reports the dataset's physical-bridge annotation. Those facts are not
interchangeable. Articulation analysis uses the undirected topology for
structural components and directed reachability for vehicle-specific impacts.
The selected origin is not returned as an ordinary junction failure.

Failure analysis counts residential access IDs and facility IDs separately.
It reports only destinations reachable before the hypothetical failure as
newly lost, so pre-existing inaccessibility is not attributed to the failed
road. Still-reachable destinations are compared by network distance to measure
detours. Alternative connection distance describes a path between the failed
segment's endpoints, not a travel-time estimate.
Failure, junction-impact, and priority results carry `is_simulated: true` even
when the selected scenario is `normal`: road/node removal is counterfactual.
The village summary's `is_simulation` flag instead describes whether a
non-normal scenario overlay was selected.

`analyse_redundancy()` compares physical alternatives and, when a vehicle is
provided, vehicle-eligible alternatives. `rank_critical_roads()` returns
explainable 0–100 scores, component values, category, affected IDs, and review
flags. Weights and category thresholds come from
`datasets/gis/scenarios/infrastructure_config.json`; health-facility access
loss and structural-bridge residential impact receive direct critical review.
The score is a configurable relative decision-support measure, not a calibrated
risk probability.

`simulate_road_restoration()` removes only a simulated closure for a
what-if comparison. Confirmed baseline closures cannot be restored by this
method. The result labels the simulation and lists remaining restrictions.
`rank_restoration_candidates()` supports residential, facility, destination,
or detour objectives. `analyse_restoration_pairs()` is explicitly bounded to
at most 12 candidates and 66 pairs; its `search_complete` and `search_coverage`
fields state whether it evaluated the whole selected search space.

`compare_vehicle_criticality()` evaluates all four configured vehicle
categories. `compare_scenario_criticality()` contrasts priority changes with
the normal scenario. `export_geojson()` writes six GeoJSON FeatureCollections
and four JSON reports, including the complete road ranking, summary,
vehicle/scenario comparisons, bridges, junctions, vulnerability overlay,
restoration candidates, and affected residential access points.

## CLI

Run commands from `backend/`:

```powershell
python -m app.routing.demo_infrastructure --scenario heavy_rain --top 5
python -m app.routing.demo_infrastructure --road R-007 --scenario normal
python -m app.routing.demo_infrastructure --restore R-027 --scenario heavy_rain
python -m app.routing.demo_infrastructure --scenario heavy_rain --compare-vehicles
python -m app.routing.demo_infrastructure --scenario heavy_rain --export
```

An invalid restoration request (for example, restoring a road in `normal`)
prints an argparse error instead of a traceback. Exports default to
`datasets/gis/processed/infrastructure/`.

## Data interpretation

- Road closures and vehicle eligibility are evaluated through
  `alternatives._build_filtered_cost_graph`, the same constraint builder used
  by existing vehicle-aware routing.
- Simulated restrictions use the existing scenario loader and transition
  functions. A simulated restoration does not change scenario files or the
  source graph.
- Centrality is weighted, normalized edge betweenness on the physical
  undirected multigraph. It indicates structural dependency, not observed
  traffic or usage.
- Residential records represent synthetic access points, not household counts
  or population. Facilities are counted by unique mapped facility ID.
- A road marked physically as a bridge is not automatically a topological
  bridge, and vice versa.
- Vehicle profile limits and scenario closures are demonstration inputs, not
  certified engineering standards or forecasts.

See [PHASE7_RESULTS.md](./PHASE7_RESULTS.md) for verified pilot results,
[INFRASTRUCTURE_API_GUIDE.md](./INFRASTRUCTURE_API_GUIDE.md) for Member 2
integration, and [INFRASTRUCTURE_UI_GUIDE.md](./INFRASTRUCTURE_UI_GUIDE.md) for
map rendering guidance.
