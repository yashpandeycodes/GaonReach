"""Non-destructive request-local scenario override builder."""

from __future__ import annotations

from typing import Any, Collection, Mapping, Sequence

from ..exceptions import InvalidScenarioError, RoadSegmentNotFoundError
from ..graph_builder import VillageRoadGraph
from .rainfall_model import evaluate_condition_transition
from .vulnerability import compute_segment_vulnerability


def build_scenario_segment_states(
    road_graph: VillageRoadGraph,
    *,
    scenario_def: Mapping[str, Any],
    sim_config: Mapping[str, Any],
    rainfall_intensity: float,
    excluded_segment_ids: Collection[str] = (),
    custom_overrides: Sequence[Mapping[str, Any]] = (),
) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    """Compute per-segment transition states and Phase 4-compatible overrides.

    Precedence (highest to lowest):
    1. Explicit ``excluded_segment_ids`` (custom closures)
    2. Explicit ``custom_overrides`` passed in request
    3. Explicit ``affected_segments`` in scenario JSON
    4. Dynamic synthetic vulnerability + rainfall intensity transition

    Never mutates ``road_graph`` or ``scenario_def``.
    """
    unknown_excl = [
        str(s) for s in excluded_segment_ids if not road_graph.has_segment(str(s))
    ]
    if unknown_excl:
        raise RoadSegmentNotFoundError(
            f"Unknown segment ID(s) in excluded_segment_ids: {sorted(unknown_excl)}.",
            details={"unknown_segment_ids": sorted(unknown_excl)},
        )

    explicit_map: dict[str, dict[str, Any]] = {}
    for item in scenario_def.get("affected_segments", []):
        sid = str(item.get("segment_id", ""))
        if sid:
            if not road_graph.has_segment(sid):
                raise RoadSegmentNotFoundError(
                    f"Scenario references unknown segment_id '{sid}'."
                )
            explicit_map[sid] = dict(item)

    for item in custom_overrides:
        if not isinstance(item, Mapping) or "segment_id" not in item:
            raise InvalidScenarioError("Custom override must be a dict with 'segment_id'.")
        sid = str(item["segment_id"])
        if not road_graph.has_segment(sid):
            raise RoadSegmentNotFoundError(
                f"Custom override references unknown segment_id '{sid}'."
            )
        explicit_map[sid] = dict(item)

    weights = sim_config.get("vulnerability_weights", {})
    thresholds = sim_config.get("transition_thresholds", {})
    custom_closed_set = {str(s) for s in excluded_segment_ids}

    segment_states: dict[str, dict[str, Any]] = {}
    routing_overrides: dict[str, dict[str, Any]] = {}

    for seg in road_graph.get_physical_segments():
        sid = str(seg["segment_id"])
        vuln = compute_segment_vulnerability(
            seg,
            rainfall_intensity=rainfall_intensity,
            weights=weights,
        )
        state = evaluate_condition_transition(
            seg,
            vulnerability=vuln,
            rainfall_intensity=rainfall_intensity,
            thresholds=thresholds,
            explicit_override=explicit_map.get(sid),
            is_custom_closed=(sid in custom_closed_set),
        )
        segment_states[sid] = state

        if state["is_simulated"] or state["closed"]:
            routing_overrides[sid] = {
                "segment_id": sid,
                "condition": state["simulated_condition"],
                "closed": state["closed"],
                "reason": state["restriction_reason"]
                or f"Simulated {state['temporary_state']}",
            }

    return segment_states, routing_overrides
