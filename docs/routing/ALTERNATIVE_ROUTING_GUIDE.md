# GaonReach — Alternative Routing Guide (Phase 5)

## 1. K-Shortest Loopless Paths on `MultiDiGraph` (`alternatives.py`)
NetworkX's built-in `shortest_simple_paths` does not support `MultiDiGraph` and would collapse parallel edges. Member 4 implements **Yen's K-shortest loopless path algorithm** directly on the vehicle-eligible `MultiDiGraph`:
- Paths are represented as exact `(from_node_id, to_node_id, segment_id)` edge tuples so parallel roads between the same node pair remain distinct.
- Candidate generation is bounded by `max_candidates` (default `30`) using `nx.subgraph_view` (non-destructive).
- Every candidate strictly enforces Phase 4 hard constraints and weighted edge costs.

## 2. Distance-Weighted Diversity & Overlap (`route_diversity.py`)
For two routes $A$ and $B$:
- `shared_length_m` = sum of `length_m` for physical segment IDs appearing in both $A$ and $B$ (opposite traversals of the same physical road count as sharing that road).
- `overlap_ratio = shared_length_m / min(length_A, length_B)`
- `diversity_score = 1 - overlap_ratio`
- Default thresholds (`DiversityConfig`): `max_overlap_ratio = 0.80`, `max_alternatives = 3`, `max_candidates = 30`.

## 3. Ranking & Explanations (`route_ranking.py`)
Candidates meeting the diversity threshold against the primary route and all already-selected alternatives are deterministically ranked by `(routing_cost, total_distance_m, -diversity_score, tuple(segment_ids))`, labelled `Alternative 1..3`, and enriched with avoided segments, shared percentages, and uncertainty flags.

## 4. Python Usage
```python
from app.routing import RoutingEngine, RoutingPolicy

engine = RoutingEngine.from_dataset()
bundle = engine.alternative_routes(
    origin_node_id="N-001",
    destination_node_id="N-011",
    vehicle="ambulance",
    policy=RoutingPolicy.VEHICLE_AWARE,
    max_alternatives=3,
)
```
