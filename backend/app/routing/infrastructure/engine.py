"""Non-destructive graph-based infrastructure vulnerability analysis."""

from __future__ import annotations

import copy
import itertools
import json
import statistics
import time
from pathlib import Path
from typing import Any, Collection, Mapping, Sequence

import networkx as nx

from ..alternatives import _build_filtered_cost_graph
from ..constants import VehicleCategory
from ..dataset_loader import DEFAULT_DATASETS_DIR, load_complete_network
from ..exceptions import InvalidNetworkError, InvalidScenarioError, RoutingError
from ..graph_builder import RoadGraphBuilder, VillageRoadGraph
from ..interfaces import VehicleSuitabilityAssessment
from ..routing_policy import CostWeightsConfig, RoutingPolicy, parse_routing_policy
from ..simulation.overrides import build_scenario_segment_states
from ..simulation.scenario_loader import (
    load_scenario_definition,
    load_simulation_config,
)
from ..vehicle_profiles import (
    VehicleProfile,
    load_vehicle_profiles,
    parse_vehicle_category,
)
from .models import (
    CriticalJunction,
    InfrastructurePriority,
    JunctionFailureResult,
    NetworkRedundancy,
    RoadRestorationResult,
    SegmentCentrality,
    SegmentFailureResult,
    StructuralBridge,
    VillageInfrastructureSummary,
)

DEFAULT_PRIORITY_WEIGHTS: dict[str, float] = {
    "residential_impact": 0.35,
    "facility_impact": 0.30,
    "detour_severity": 0.15,
    "network_dependency": 0.10,
    "redundancy_loss": 0.10,
}
PRIORITY_THRESHOLDS = {"critical": 75.0, "high": 50.0, "medium": 25.0}
MAP_CATEGORIES = {
    "critical": "#dc2626",
    "high": "#f97316",
    "medium": "#f59e0b",
    "low": "#16a34a",
    "insufficient_information": "#64748b",
    "restoration_candidate": "#2563eb",
}
MAX_RESTORATION_PAIR_CANDIDATES = 12
MAX_RESTORATION_PAIRS = 66


def _feature_maps(
    facilities_fc: Mapping[str, Any],
    residential_fc: Mapping[str, Any],
) -> tuple[dict[str, str], dict[str, str], dict[str, dict[str, Any]]]:
    facility_nodes: dict[str, str] = {}
    facility_properties: dict[str, dict[str, Any]] = {}
    for feature in facilities_fc.get("features", []):
        props = feature["properties"]
        facility_id = str(props["id"])
        facility_nodes[facility_id] = str(props["access_node_id"])
        facility_properties[facility_id] = dict(props)
    residential_nodes = {
        str(feature["properties"]["id"]): str(feature["properties"]["node_id"])
        for feature in residential_fc.get("features", [])
    }
    return facility_nodes, residential_nodes, facility_properties


class InfrastructureEngine:
    """Analyze network dependency, road failures, and hypothetical restoration.

    All evaluation operates on a physical multigraph or request-local
    ``MultiDiGraph`` view. The source routing graph is never modified.
    """

    def __init__(
        self,
        road_graph: VillageRoadGraph,
        *,
        facilities_fc: Mapping[str, Any] | None = None,
        residential_fc: Mapping[str, Any] | None = None,
        scenarios_dir: Path | str | None = None,
        sim_config: Mapping[str, Any] | None = None,
        profile_registry: Mapping[VehicleCategory, VehicleProfile] | None = None,
        assessments: Sequence[
            VehicleSuitabilityAssessment | Mapping[str, Any]
        ] | None = None,
        priority_weights: Mapping[str, float] | None = None,
        priority_thresholds: Mapping[str, float] | None = None,
    ) -> None:
        if road_graph.node_count == 0:
            raise InvalidNetworkError("Cannot analyze an empty road network.")
        self.road_graph = road_graph
        self.facilities_fc = dict(facilities_fc or {"features": []})
        self.residential_fc = dict(residential_fc or {"features": []})
        (
            self.facility_node_map,
            self.residential_node_map,
            self.facility_properties,
        ) = _feature_maps(self.facilities_fc, self.residential_fc)
        self.scenarios_dir = Path(scenarios_dir) if scenarios_dir else None
        self.sim_config = dict(sim_config or load_simulation_config(self.scenarios_dir))
        self.profiles = dict(profile_registry or load_vehicle_profiles())
        self.assessments = list(assessments or [])
        self.priority_weights = dict(priority_weights or DEFAULT_PRIORITY_WEIGHTS)
        self.priority_thresholds = dict(priority_thresholds or PRIORITY_THRESHOLDS)
        if set(self.priority_weights) != set(DEFAULT_PRIORITY_WEIGHTS):
            raise ValueError(
                f"Priority weights must define exactly: {sorted(DEFAULT_PRIORITY_WEIGHTS)}."
            )
        if any(not isinstance(value, (int, float)) or value < 0 for value in self.priority_weights.values()):
            raise ValueError("Priority weights must be non-negative numbers.")
        weight_total = sum(self.priority_weights.values())
        if weight_total <= 0:
            raise ValueError("At least one priority weight must be positive.")
        if set(self.priority_thresholds) != {"critical", "high", "medium"}:
            raise ValueError(
                "Priority thresholds must define critical, high, and medium categories."
            )
        if any(
            not isinstance(value, (int, float)) or not 0 <= value <= 100
            for value in self.priority_thresholds.values()
        ):
            raise ValueError("Priority thresholds must be between 0 and 100.")
        self.priority_weights = {
            key: float(value) / weight_total
            for key, value in self.priority_weights.items()
        }
        self._segments = {
            str(item["segment_id"]): item for item in road_graph.get_physical_segments()
        }
        self._physical_graph = self._build_physical_graph()
        self._graph_bridge_ids = self._find_graph_bridge_ids()

    @classmethod
    def from_dataset(cls, data_dir: Path | str | None = None) -> InfrastructureEngine:
        network = load_complete_network(data_dir)
        graph = RoadGraphBuilder().build_from_geojson(network)
        base = Path(data_dir) if data_dir is not None else DEFAULT_DATASETS_DIR
        scenarios_dir = base / "scenarios"
        config_path = scenarios_dir / "infrastructure_config.json"
        config: dict[str, Any] = {}
        if config_path.is_file():
            config = json.loads(config_path.read_text(encoding="utf-8"))
        return cls(
            graph,
            facilities_fc=network["facilities"],
            residential_fc=network["residential_access"],
            scenarios_dir=scenarios_dir,
            priority_weights=config.get("priority_weights"),
            priority_thresholds=config.get("priority_thresholds"),
        )

    @classmethod
    def from_network_data(
        cls,
        road_graph: VillageRoadGraph,
        *,
        facilities_fc: Mapping[str, Any] | None = None,
        residential_fc: Mapping[str, Any] | None = None,
        scenarios_dir: Path | str | None = None,
        assessments: Sequence[
            VehicleSuitabilityAssessment | Mapping[str, Any]
        ] | None = None,
    ) -> InfrastructureEngine:
        """Create a standalone engine from Member 2's in-memory network data."""
        return cls(
            road_graph,
            facilities_fc=facilities_fc,
            residential_fc=residential_fc,
            scenarios_dir=scenarios_dir,
            assessments=assessments,
        )

    @property
    def physical_segment_count(self) -> int:
        return len(self._segments)

    def _build_physical_graph(self) -> nx.MultiGraph:
        physical = nx.MultiGraph()
        for node_id, attributes in self.road_graph.graph.nodes(data=True):
            physical.add_node(node_id, **dict(attributes))
        for segment in self._segments.values():
            edge_attributes = dict(segment)
            edge_attributes["segment_id"] = str(segment["segment_id"])
            edge_attributes["length_m"] = float(segment["length_m"])
            physical.add_edge(
                str(segment["start_node_id"]),
                str(segment["end_node_id"]),
                key=str(segment["segment_id"]),
                **edge_attributes,
            )
        return physical

    def _find_graph_bridge_ids(self) -> set[str]:
        bridge_pairs = {frozenset(pair) for pair in nx.bridges(self._physical_graph)}
        result: set[str] = set()
        for u, v, key in self._physical_graph.edges(keys=True):
            if (
                frozenset((u, v)) in bridge_pairs
                and self._physical_graph.number_of_edges(u, v) == 1
            ):
                result.add(str(key))
        return result

    def _scenario_overrides(
        self,
        scenario: str,
        *,
        custom_closed_segment_ids: Collection[str] = (),
        scenario_overrides: Mapping[str, Any] | Sequence[Mapping[str, Any]] | None = None,
    ) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
        definition = load_scenario_definition(
            scenario,
            scenarios_dir=self.scenarios_dir,
            sim_config=self.sim_config,
        )
        intensity = float(definition.get("severity_index", 0.0))
        states, generated = build_scenario_segment_states(
            self.road_graph,
            scenario_def=definition,
            sim_config=self.sim_config,
            rainfall_intensity=intensity,
            excluded_segment_ids=custom_closed_segment_ids,
        )
        merged = {key: dict(value) for key, value in generated.items()}
        if isinstance(scenario_overrides, Mapping):
            if isinstance(scenario_overrides.get("affected_segments"), list):
                supplied = scenario_overrides["affected_segments"]
                for item in supplied:
                    sid = str(item.get("segment_id", ""))
                    if sid:
                        merged[sid] = {**merged.get(sid, {}), **dict(item)}
            else:
                for sid, value in scenario_overrides.items():
                    if isinstance(value, Mapping):
                        merged[str(sid)] = {
                            **merged.get(str(sid), {}),
                            **dict(value),
                        }
        elif scenario_overrides is not None:
            for item in scenario_overrides:
                sid = str(item.get("segment_id", ""))
                if sid:
                    merged[sid] = {**merged.get(sid, {}), **dict(item)}
        unknown = sorted(set(merged) - self._segments.keys())
        if unknown:
            raise InvalidScenarioError(
                f"Scenario overrides reference unknown road IDs: {unknown}.",
                details={"unknown_segment_ids": unknown},
            )
        return states, merged

    def _filtered_graph(
        self,
        *,
        vehicle: VehicleCategory | str,
        policy: RoutingPolicy | str,
        overrides: Mapping[str, Mapping[str, Any]],
        excluded_segment_ids: Collection[str] = (),
    ) -> tuple[nx.MultiDiGraph, dict[str, Any]]:
        category = parse_vehicle_category(vehicle)
        parsed_policy = parse_routing_policy(policy)
        unknown = sorted(set(map(str, excluded_segment_ids)) - self._segments.keys())
        if unknown:
            raise RoutingError(
                f"Unknown road segment ID(s): {unknown}.",
                code="segment_not_found",
                details={"unknown_segment_ids": unknown},
            )
        graph, decisions, _ = _build_filtered_cost_graph(
            self.road_graph,
            profile=self.profiles[category],
            policy=parsed_policy,
            assessments=self.assessments,
            explicit_closures=excluded_segment_ids,
            scenario_map=overrides,
            reference_time=None,
            weights=CostWeightsConfig(),
        )
        return graph, decisions

    @staticmethod
    def _reachable(graph: nx.MultiDiGraph, origin_node_id: str) -> set[str]:
        if origin_node_id not in graph:
            raise RoutingError(
                f"Origin node '{origin_node_id}' does not exist.",
                code="node_not_found",
                details={"node_id": origin_node_id},
            )
        return {origin_node_id, *nx.descendants(graph, origin_node_id)}

    @staticmethod
    def _distances(graph: nx.MultiDiGraph, origin_node_id: str) -> dict[str, float]:
        return {
            str(node): float(distance)
            for node, distance in nx.single_source_dijkstra_path_length(
                graph, origin_node_id, weight="length_m"
            ).items()
        }

    def _destinations(
        self, reachable_nodes: set[str]
    ) -> tuple[list[str], list[str]]:
        residential = sorted(
            rid
            for rid, node_id in self.residential_node_map.items()
            if node_id in reachable_nodes
        )
        facilities = sorted(
            fid
            for fid, node_id in self.facility_node_map.items()
            if node_id in reachable_nodes
        )
        return residential, facilities

    @staticmethod
    def _access_percent(reachable: int, total: int) -> float | None:
        return round(reachable * 100.0 / total, 2) if total else None

    def _alternative_connection(
        self,
        graph: nx.MultiDiGraph,
        segment: Mapping[str, Any],
    ) -> tuple[bool, float | None]:
        segment_id = str(segment["segment_id"])
        start = str(segment["start_node_id"])
        end = str(segment["end_node_id"])
        without_segment = nx.subgraph_view(
            graph,
            filter_edge=lambda *edge: str(edge[2]) != segment_id,
        )
        if not nx.has_path(without_segment, start, end):
            return False, None
        distance = nx.shortest_path_length(
            without_segment, start, end, weight="length_m"
        )
        return True, round(float(distance), 2)

    def _failure_result(
        self,
        segment_id: str,
        *,
        origin_node_id: str,
        vehicle: VehicleCategory,
        scenario: str,
        baseline_graph: nx.MultiDiGraph,
        decisions: Mapping[str, Any],
        baseline_distances: Mapping[str, float],
        baseline_residential: Sequence[str],
        baseline_facilities: Sequence[str],
        structural_ids: set[str],
        active_overrides: Mapping[str, Mapping[str, Any]],
    ) -> SegmentFailureResult:
        segment = self._segments[segment_id]
        decision = decisions[segment_id]
        current_override = active_overrides.get(segment_id, {})
        was_scenario_closed = bool(current_override.get("closed"))
        already_closed = bool(segment.get("is_closed_confirmed")) or was_scenario_closed
        eligible = bool(decision.is_traversable)
        if not eligible or already_closed:
            status = "already_restricted" if already_closed else "vehicle_ineligible"
            return SegmentFailureResult(
                segment_id=segment_id,
                road_name=str(segment.get("name", segment_id)),
                status=status,
                is_structural_bridge=segment_id in structural_ids,
                is_physical_bridge=bool(segment.get("is_bridge")),
                vehicle=vehicle.value,
                scenario=scenario,
                vehicle_eligible_before_failure=eligible,
                baseline_reachable_destination_count=len(baseline_residential)
                + len(baseline_facilities),
                remaining_reachable_destination_count=len(baseline_residential)
                + len(baseline_facilities),
                baseline_accessibility_percent=self._access_percent(
                    len(baseline_residential) + len(baseline_facilities),
                    len(self.residential_node_map) + len(self.facility_node_map),
                ),
                remaining_accessibility_percent=self._access_percent(
                    len(baseline_residential) + len(baseline_facilities),
                    len(self.residential_node_map) + len(self.facility_node_map),
                ),
                newly_isolated_residential_ids=[],
                residential_loss_percentage=0.0
                if baseline_residential
                else None,
                newly_inaccessible_facility_ids=[],
                destinations_with_detour=0,
                average_additional_distance_m=None,
                median_additional_distance_m=None,
                maximum_additional_distance_m=None,
                total_additional_distance_m=None,
                alternative_connection_available=False,
                alternative_connection_distance_m=None,
                detour_ratio=None,
                explanation=(
                    f"{segment.get('name', segment_id)} ({segment_id}) is already "
                    "unavailable in the selected network state; this analysis does "
                    "not attribute existing access loss to a second failure."
                ),
                limitations=["No additional failure impact is attributed to this road."],
            )

        after_graph = nx.subgraph_view(
            baseline_graph,
            filter_edge=lambda *edge: str(edge[2]) != segment_id,
        )
        after_nodes = self._reachable(after_graph, origin_node_id)
        after_residential, after_facilities = self._destinations(after_nodes)
        newly_isolated = sorted(set(baseline_residential) - set(after_residential))
        newly_inaccessible = sorted(set(baseline_facilities) - set(after_facilities))
        after_distances = self._distances(after_graph, origin_node_id)
        detours = [
            max(0.0, after_distances[self.residential_node_map[rid]] - baseline_distances[
                self.residential_node_map[rid]
            ])
            for rid in baseline_residential
            if self.residential_node_map[rid] in after_distances
            and self.residential_node_map[rid] in baseline_distances
        ]
        detours.extend(
            max(
                0.0,
                after_distances[self.facility_node_map[fid]]
                - baseline_distances[self.facility_node_map[fid]],
            )
            for fid in baseline_facilities
            if self.facility_node_map[fid] in after_distances
            and self.facility_node_map[fid] in baseline_distances
        )
        detours = [value for value in detours if value > 0.01]
        alternative, alt_distance = self._alternative_connection(
            baseline_graph, segment
        )
        length = float(segment["length_m"])
        distance_values = [round(value, 2) for value in detours]
        total_destinations = len(self.residential_node_map) + len(self.facility_node_map)
        remaining_count = len(after_residential) + len(after_facilities)
        lost = len(newly_isolated) + len(newly_inaccessible)
        name = str(segment.get("name", segment_id))
        parts = [
            f"Closing {name} ({segment_id}) newly isolates {len(newly_isolated)} "
            f"mapped residential access point(s) and makes {len(newly_inaccessible)} "
            f"mapped essential facility/facilities inaccessible from {origin_node_id}."
        ]
        if distance_values:
            parts.append(
                f"{len(distance_values)} still-accessible destination(s) experience "
                f"a mean additional network distance of "
                f"{statistics.mean(distance_values):.1f} m."
            )
        elif not lost:
            parts.append("No mapped destination access or distance impact was measured.")
        return SegmentFailureResult(
            segment_id=segment_id,
            road_name=name,
            status="evaluated",
            is_structural_bridge=segment_id in structural_ids,
            is_physical_bridge=bool(segment.get("is_bridge")),
            vehicle=vehicle.value,
            scenario=scenario,
            vehicle_eligible_before_failure=True,
            baseline_reachable_destination_count=len(baseline_residential)
            + len(baseline_facilities),
            remaining_reachable_destination_count=remaining_count,
            baseline_accessibility_percent=self._access_percent(
                len(baseline_residential) + len(baseline_facilities),
                total_destinations,
            ),
            remaining_accessibility_percent=self._access_percent(
                remaining_count, total_destinations
            ),
            newly_isolated_residential_ids=newly_isolated,
            residential_loss_percentage=(
                round(100.0 * len(newly_isolated) / len(baseline_residential), 2)
                if baseline_residential
                else None
            ),
            newly_inaccessible_facility_ids=newly_inaccessible,
            destinations_with_detour=len(distance_values),
            average_additional_distance_m=(
                round(statistics.mean(distance_values), 2) if distance_values else None
            ),
            median_additional_distance_m=(
                round(statistics.median(distance_values), 2) if distance_values else None
            ),
            maximum_additional_distance_m=max(distance_values) if distance_values else None,
            total_additional_distance_m=(
                round(sum(distance_values), 2) if distance_values else None
            ),
            alternative_connection_available=alternative,
            alternative_connection_distance_m=alt_distance,
            detour_ratio=round(alt_distance / length, 3)
            if alt_distance is not None and length > 0
            else None,
            explanation=" ".join(parts),
            limitations=[
                "Residential records are synthetic access points, not population counts.",
                "Edge betweenness is a network dependency indicator, not measured traffic.",
            ],
        )

    def analyse_segment_failure(
        self,
        segment_id: str,
        *,
        origin_node_id: str = "N-001",
        vehicle: VehicleCategory | str = VehicleCategory.AMBULANCE,
        scenario: str = "normal",
        policy: RoutingPolicy | str = RoutingPolicy.VEHICLE_AWARE,
        scenario_overrides: Mapping[str, Any] | Sequence[Mapping[str, Any]] | None = None,
        excluded_segment_ids: Collection[str] = (),
    ) -> SegmentFailureResult:
        if segment_id not in self._segments:
            raise RoutingError(
                f"Unknown road segment ID '{segment_id}'.",
                code="segment_not_found",
                details={"segment_id": segment_id},
            )
        category = parse_vehicle_category(vehicle)
        _, overrides = self._scenario_overrides(
            scenario, scenario_overrides=scenario_overrides
        )
        graph, decisions = self._filtered_graph(
            vehicle=category,
            policy=policy,
            overrides=overrides,
            excluded_segment_ids=excluded_segment_ids,
        )
        baseline_nodes = self._reachable(graph, origin_node_id)
        baseline_distances = self._distances(graph, origin_node_id)
        baseline_residential, baseline_facilities = self._destinations(baseline_nodes)
        return self._failure_result(
            segment_id,
            origin_node_id=origin_node_id,
            vehicle=category,
            scenario=scenario,
            baseline_graph=graph,
            decisions=decisions,
            baseline_distances=baseline_distances,
            baseline_residential=baseline_residential,
            baseline_facilities=baseline_facilities,
            structural_ids=self._graph_bridge_ids,
            active_overrides=overrides,
        )

    def find_structural_bridges(self) -> list[StructuralBridge]:
        components_before = nx.number_connected_components(self._physical_graph)
        results: list[StructuralBridge] = []
        for segment_id in sorted(self._graph_bridge_ids):
            segment = self._segments[segment_id]
            start = str(segment["start_node_id"])
            end = str(segment["end_node_id"])
            without = self._physical_graph.copy()
            without.remove_edge(start, end, key=segment_id)
            components = [
                sorted(str(node) for node in group)
                for group in nx.connected_components(without)
            ]
            components.sort(key=lambda group: (group[0] if group else ""))
            results.append(
                StructuralBridge(
                    segment_id=segment_id,
                    road_name=str(segment.get("name", segment_id)),
                    start_node_id=start,
                    end_node_id=end,
                    geometry={
                        "type": "LineString",
                        "coordinates": copy.deepcopy(segment.get("coordinates", [])),
                    },
                    is_physical_bridge=bool(segment.get("is_bridge")),
                    component_count_before=components_before,
                    component_count_after=len(components),
                    separated_node_components=components,
                    provenance=str(segment.get("source", self.road_graph.provenance)),
                )
            )
        return results

    def find_critical_junctions(
        self,
        *,
        origin_node_id: str | None = None,
        vehicle: VehicleCategory | str | None = None,
        scenario: str = "normal",
        policy: RoutingPolicy | str = RoutingPolicy.VEHICLE_AWARE,
    ) -> list[CriticalJunction]:
        category = parse_vehicle_category(vehicle) if vehicle is not None else None
        graph = self._physical_graph
        eligible_graph: nx.MultiDiGraph | None = None
        if category is not None:
            _, overrides = self._scenario_overrides(scenario)
            eligible_graph, _ = self._filtered_graph(
                vehicle=category, policy=policy, overrides=overrides
            )
            graph = nx.MultiGraph()
            graph.add_nodes_from(eligible_graph.nodes(data=True))
            traversable_ids = {
                str(edge[2]) for edge in eligible_graph.edges(keys=True)
            }
            for segment_id in sorted(traversable_ids):
                segment = self._segments[segment_id]
                graph.add_edge(
                    str(segment["start_node_id"]),
                    str(segment["end_node_id"]),
                    key=segment_id,
                    **dict(segment),
                )

        before_count = nx.number_connected_components(graph)
        results: list[CriticalJunction] = []
        for node_id in sorted(nx.articulation_points(graph), key=str):
            if origin_node_id is not None and str(node_id) == origin_node_id:
                continue
            without = graph.copy()
            without.remove_node(node_id)
            after_count = nx.number_connected_components(without)
            if category is None:
                reachable_before = set(graph.nodes)
                reachable_after: set[str] = set()
                for component in nx.connected_components(without):
                    if origin_node_id is None or origin_node_id in component:
                        reachable_after.update(component)
            else:
                assert eligible_graph is not None
                before_directed = self._reachable(eligible_graph, origin_node_id or str(node_id))
                after_directed_graph = nx.subgraph_view(
                    eligible_graph, filter_node=lambda item: item != node_id
                )
                after_directed = (
                    self._reachable(after_directed_graph, origin_node_id)
                    if origin_node_id is not None and origin_node_id != node_id
                    else set()
                )
                reachable_before = before_directed
                reachable_after = after_directed
            base_residential, base_facilities = self._destinations(reachable_before)
            after_residential, after_facilities = self._destinations(reachable_after)
            attrs = self.road_graph.graph.nodes[node_id]
            connected_segments = sorted(
                str(edge[2])
                for edge in self._physical_graph.edges(node_id, keys=True)
            )
            kind = (
                "scenario_induced"
                if scenario != "normal"
                else "vehicle_access"
                if category is not None
                else "structural"
            )
            results.append(
                CriticalJunction(
                    node_id=str(node_id),
                    junction_name=str(attrs.get("name", node_id)),
                    coordinates=(float(attrs["lon"]), float(attrs["lat"])),
                    connected_segment_ids=connected_segments,
                    component_count_before=before_count,
                    component_count_after=after_count,
                    affected_residential_ids=sorted(
                        set(base_residential) - set(after_residential)
                    ),
                    affected_facility_ids=sorted(
                        set(base_facilities) - set(after_facilities)
                    ),
                    vehicle=category.value if category is not None else None,
                    scenario=scenario,
                    criticality_type=kind,
                    explanation=(
                        f"Removing junction {attrs.get('name', node_id)} ({node_id}) "
                        f"increases physical components from {before_count} to "
                        f"{after_count}; mapped destination impacts are computed "
                        "relative to the selected origin and directed eligible network."
                    ),
                )
            )
        return results

    def calculate_edge_centrality(self) -> list[SegmentCentrality]:
        values = nx.edge_betweenness_centrality(
            self._physical_graph, normalized=True, weight="length_m"
        )
        by_segment: dict[str, float] = {}
        for edge, value in values.items():
            segment_id = str(edge[2]) if len(edge) > 2 else ""
            if segment_id:
                by_segment[segment_id] = float(value)
        return [
            SegmentCentrality(
                segment_id=sid,
                road_name=str(self._segments[sid].get("name", sid)),
                edge_betweenness=round(min(1.0, max(0.0, by_segment.get(sid, 0.0))), 8),
            )
            for sid in sorted(self._segments)
        ]

    def analyse_redundancy(
        self,
        *,
        vehicle: VehicleCategory | str | None = None,
        scenario: str = "normal",
        policy: RoutingPolicy | str = RoutingPolicy.VEHICLE_AWARE,
    ) -> list[NetworkRedundancy]:
        _, overrides = self._scenario_overrides(scenario)
        eligible: nx.MultiDiGraph | None = None
        if vehicle is not None:
            eligible, _ = self._filtered_graph(
                vehicle=vehicle, policy=policy, overrides=overrides
            )
        results: list[NetworkRedundancy] = []
        for segment_id in sorted(self._segments):
            segment = self._segments[segment_id]
            start = str(segment["start_node_id"])
            end = str(segment["end_node_id"])
            without = nx.subgraph_view(
                self._physical_graph,
                filter_edge=lambda *edge, sid=segment_id: str(edge[2]) != sid,
            )
            available = nx.has_path(without, start, end)
            distance = (
                float(nx.shortest_path_length(without, start, end, weight="length_m"))
                if available
                else None
            )
            vehicle_available: bool | None = None
            if eligible is not None:
                eligible_without = nx.subgraph_view(
                    eligible,
                    filter_edge=lambda *edge, sid=segment_id: str(edge[2]) != sid,
                )
                vehicle_available = nx.has_path(eligible_without, start, end)
            results.append(
                NetworkRedundancy(
                    segment_id=segment_id,
                    road_name=str(segment.get("name", segment_id)),
                    is_only_physical_connection=not available,
                    alternative_connection_available=available,
                    alternative_connection_distance_m=(
                        round(distance, 2) if distance is not None else None
                    ),
                    segment_length_m=float(segment["length_m"]),
                    detour_ratio=round(distance / float(segment["length_m"]), 3)
                    if distance is not None
                    else None,
                    vehicle_alternative_available=vehicle_available,
                    scenario_alternative_available=vehicle_available,
                )
            )
        return results

    def rank_critical_roads(
        self,
        *,
        origin_node_id: str = "N-001",
        vehicle: VehicleCategory | str = VehicleCategory.AMBULANCE,
        scenario: str = "normal",
        policy: RoutingPolicy | str = RoutingPolicy.VEHICLE_AWARE,
        top: int | None = None,
        custom_closed_segment_ids: Collection[str] = (),
        scenario_overrides: Mapping[str, Any] | Sequence[Mapping[str, Any]] | None = None,
    ) -> list[InfrastructurePriority]:
        category = parse_vehicle_category(vehicle)
        _, overrides = self._scenario_overrides(
            scenario,
            custom_closed_segment_ids=custom_closed_segment_ids,
            scenario_overrides=scenario_overrides,
        )
        graph, decisions = self._filtered_graph(
            vehicle=category, policy=policy, overrides=overrides
        )
        baseline_nodes = self._reachable(graph, origin_node_id)
        baseline_distances = self._distances(graph, origin_node_id)
        baseline_residential, baseline_facilities = self._destinations(baseline_nodes)
        centralities = {
            item.segment_id: item.edge_betweenness
            for item in self.calculate_edge_centrality()
        }
        max_centrality = max(centralities.values(), default=0.0)
        failure_results = [
            self._failure_result(
                sid,
                origin_node_id=origin_node_id,
                vehicle=category,
                scenario=scenario,
                baseline_graph=graph,
                decisions=decisions,
                baseline_distances=baseline_distances,
                baseline_residential=baseline_residential,
                baseline_facilities=baseline_facilities,
                structural_ids=self._graph_bridge_ids,
                active_overrides=overrides,
            )
            for sid in sorted(self._segments)
        ]
        max_detour = max(
            (
                result.average_additional_distance_m or 0.0
                for result in failure_results
                if result.status == "evaluated"
            ),
            default=0.0,
        )
        results: list[InfrastructurePriority] = []
        total_res = len(baseline_residential)
        total_fac = len(baseline_facilities)
        health_ids = {
            fid
            for fid, props in self.facility_properties.items()
            if str(props.get("category", "")).lower()
            in {"health_centre", "health_center", "hospital", "clinic"}
        }
        for result in failure_results:
            if result.status != "evaluated":
                components: dict[str, float | None] = {
                    key: None for key in self.priority_weights
                }
                score = 0.0
                category_name = "insufficient_information"
            else:
                components = {
                    "residential_impact": (
                        len(result.newly_isolated_residential_ids) / total_res
                        if total_res
                        else None
                    ),
                    "facility_impact": (
                        len(result.newly_inaccessible_facility_ids) / total_fac
                        if total_fac
                        else None
                    ),
                    "detour_severity": (
                        min(1.0, (result.average_additional_distance_m or 0.0) / max_detour)
                        if max_detour
                        else 0.0
                    ),
                    "network_dependency": (
                        centralities[result.segment_id] / max_centrality
                        if max_centrality
                        else 0.0
                    ),
                    "redundancy_loss": (
                        0.0 if result.alternative_connection_available else 1.0
                    ),
                }
                weighted = [
                    self.priority_weights[key] * (components[key] or 0.0)
                    for key in self.priority_weights
                ]
                score = round(100.0 * sum(weighted), 2)
                if (
                    health_ids.intersection(result.newly_inaccessible_facility_ids)
                    or (result.is_structural_bridge and result.newly_isolated_residential_ids)
                ):
                    category_name = "critical"
                elif score >= float(self.priority_thresholds["critical"]):
                    category_name = "critical"
                elif score >= float(self.priority_thresholds["high"]):
                    category_name = "high"
                elif score >= float(self.priority_thresholds["medium"]):
                    category_name = "medium"
                else:
                    category_name = "low"
            review_flags = []
            if health_ids.intersection(result.newly_inaccessible_facility_ids):
                review_flags.append("mapped_health_facility_access_affected")
            if result.status != "evaluated":
                review_flags.append("failure_not_evaluated_under_current_eligibility")
            results.append(
                InfrastructurePriority(
                    rank=1,
                    segment_id=result.segment_id,
                    road_name=result.road_name,
                    priority_score=score,
                    category=category_name,
                    score_components=components,
                    affected_residential_ids=result.newly_isolated_residential_ids,
                    affected_facility_ids=result.newly_inaccessible_facility_ids,
                    failure_result=result,
                    review_flags=review_flags,
                    explanation=(
                        f"{result.road_name} is classified {category_name} for "
                        f"{category.value} under {scenario}; measured failure impacts "
                        f"include {len(result.newly_isolated_residential_ids)} "
                        "residential access point(s) and "
                        f"{len(result.newly_inaccessible_facility_ids)} facility/facilities. "
                        f"Composite decision-support score: {score:.2f}/100."
                    ),
                )
            )
        results.sort(
            key=lambda item: (
                item.category == "insufficient_information",
                -len(item.affected_facility_ids),
                -len(item.affected_residential_ids),
                -(item.failure_result.average_additional_distance_m or 0.0),
                -item.priority_score,
                item.segment_id,
            )
        )
        for rank, item in enumerate(results, start=1):
            item.rank = rank
        return results[:top] if top is not None else results

    def analyse_village(
        self,
        *,
        origin_node_id: str = "N-001",
        vehicle: VehicleCategory | str = VehicleCategory.AMBULANCE,
        scenario: str = "normal",
        policy: RoutingPolicy | str = RoutingPolicy.VEHICLE_AWARE,
        top: int = 5,
    ) -> VillageInfrastructureSummary:
        priorities = self.rank_critical_roads(
            origin_node_id=origin_node_id,
            vehicle=vehicle,
            scenario=scenario,
            policy=policy,
            top=None,
        )
        junctions = self.find_critical_junctions(
            origin_node_id=origin_node_id,
            vehicle=vehicle,
            scenario=scenario,
            policy=policy,
        )
        _, baseline_overrides = self._scenario_overrides("normal")
        baseline_graph, _ = self._filtered_graph(
            vehicle=vehicle, policy=policy, overrides=baseline_overrides
        )
        base_nodes = self._reachable(baseline_graph, origin_node_id)
        base_res, base_facilities = self._destinations(base_nodes)
        _, overrides = self._scenario_overrides(scenario)
        graph, _ = self._filtered_graph(
            vehicle=vehicle, policy=policy, overrides=overrides
        )
        scenario_nodes = self._reachable(graph, origin_node_id)
        res, facilities = self._destinations(scenario_nodes)
        denominator = len(self.residential_node_map) + len(self.facility_node_map)
        baseline_accessibility = self._access_percent(
            len(base_res) + len(base_facilities), denominator
        )
        scenario_accessibility = self._access_percent(
            len(res) + len(facilities), denominator
        )
        is_simulated = scenario != "normal" or bool(overrides)
        restoration_candidates = (
            self.rank_restoration_candidates(
                scenario=scenario,
                origin_node_id=origin_node_id,
                vehicle=vehicle,
                policy=policy,
            )
            if is_simulated
            else []
        )
        limitations = [
            "All pilot village geometries and destination records are synthetic.",
            "Residential access points are not population estimates.",
            "Priority categories support inspection planning and are not repair orders.",
            "Vehicle profiles use configurable demonstration values, not certified safety limits.",
        ]
        summary = {
            "total_physical_segments": self.physical_segment_count,
            "critical_roads": sum(
                p.category == "critical" for p in priorities
            ),
            "high_priority_roads": sum(p.category == "high" for p in priorities),
            "critical_junctions": len(junctions),
            "structural_bridges": len(self._graph_bridge_ids),
            "baseline_accessibility_percent": baseline_accessibility,
            "scenario_accessibility_percent": scenario_accessibility,
            "reachable_residential_access_points": len(res),
            "reachable_essential_facilities": len(facilities),
        }
        return VillageInfrastructureSummary(
            village_id=self.road_graph.village_id,
            vehicle=parse_vehicle_category(vehicle).value,
            scenario=scenario,
            is_simulation=is_simulated,
            summary=summary,
            priority_roads=priorities[:top],
            critical_junctions=junctions,
            restoration_candidates=restoration_candidates[:top],
            recommended_inspections=[
                item.segment_id
                for item in priorities
                if item.category in {"critical", "high"}
            ][:top],
            limitations=limitations,
        )

    def analyse_junction_failure(
        self,
        node_id: str,
        *,
        origin_node_id: str = "N-001",
        vehicle: VehicleCategory | str = VehicleCategory.AMBULANCE,
        scenario: str = "normal",
        policy: RoutingPolicy | str = RoutingPolicy.VEHICLE_AWARE,
    ) -> JunctionFailureResult:
        if node_id not in self.road_graph.graph:
            raise RoutingError(
                f"Unknown junction node ID '{node_id}'.",
                code="node_not_found",
                details={"node_id": node_id},
            )
        attrs = self.road_graph.graph.nodes[node_id]
        before_count = nx.number_connected_components(self._physical_graph)
        if node_id == origin_node_id:
            return JunctionFailureResult(
                node_id=node_id,
                junction_name=str(attrs.get("name", node_id)),
                component_count_before=before_count,
                component_count_after=before_count,
                affected_residential_ids=[],
                affected_facility_ids=[],
                origin_node_id=origin_node_id,
                removed_origin=True,
            )
        _, overrides = self._scenario_overrides(scenario)
        graph, _ = self._filtered_graph(
            vehicle=vehicle, policy=policy, overrides=overrides
        )
        base_nodes = self._reachable(graph, origin_node_id)
        base_residential, base_facilities = self._destinations(base_nodes)
        without_node = nx.subgraph_view(
            graph, filter_node=lambda candidate: candidate != node_id
        )
        remaining_nodes = self._reachable(without_node, origin_node_id)
        remaining_residential, remaining_facilities = self._destinations(
            remaining_nodes
        )
        physical_after = self._physical_graph.copy()
        physical_after.remove_node(node_id)
        return JunctionFailureResult(
            node_id=node_id,
            junction_name=str(attrs.get("name", node_id)),
            component_count_before=before_count,
            component_count_after=nx.number_connected_components(physical_after),
            affected_residential_ids=sorted(
                set(base_residential) - set(remaining_residential)
            ),
            affected_facility_ids=sorted(
                set(base_facilities) - set(remaining_facilities)
            ),
            origin_node_id=origin_node_id,
        )

    def _restoration_result(
        self,
        segment_id: str,
        *,
        origin_node_id: str,
        vehicle: VehicleCategory | str,
        scenario: str,
        policy: RoutingPolicy | str,
        overrides: Mapping[str, Mapping[str, Any]],
    ) -> RoadRestorationResult:
        segment = self._segments[segment_id]
        current_override = dict(overrides.get(segment_id, {}))
        if not current_override.get("closed"):
            raise InvalidScenarioError(
                f"Road {segment_id} is not closed in scenario '{scenario}'.",
                details={"segment_id": segment_id, "scenario": scenario},
            )
        if segment.get("is_closed_confirmed"):
            raise InvalidScenarioError(
                f"Road {segment_id} has a confirmed baseline closure and cannot be "
                "restored by removing a simulated restriction.",
                details={"segment_id": segment_id},
            )
        current_graph, _ = self._filtered_graph(
            vehicle=vehicle, policy=policy, overrides=overrides
        )
        current_nodes = self._reachable(current_graph, origin_node_id)
        current_distances = self._distances(current_graph, origin_node_id)
        current_residential, current_facilities = self._destinations(current_nodes)
        restored_overrides = {key: dict(value) for key, value in overrides.items()}
        restored_overrides[segment_id] = {
            "segment_id": segment_id,
            "closed": False,
            "restored_in_scenario": True,
            "reason": "Hypothetical removal of this simulated closure only.",
        }
        restored_graph, _ = self._filtered_graph(
            vehicle=vehicle, policy=policy, overrides=restored_overrides
        )
        restored_nodes = self._reachable(restored_graph, origin_node_id)
        restored_distances = self._distances(restored_graph, origin_node_id)
        restored_residential, restored_facilities = self._destinations(restored_nodes)
        all_destinations = len(self.residential_node_map) + len(self.facility_node_map)
        current_count = len(current_residential) + len(current_facilities)
        restored_count = len(restored_residential) + len(restored_facilities)
        shared_ids = set(current_residential) & set(restored_residential)
        shared_ids.update(set(current_facilities) & set(restored_facilities))
        avoided_distance = 0.0
        for destination_id in shared_ids:
            node_id = self.residential_node_map.get(
                destination_id, self.facility_node_map.get(destination_id)
            )
            if node_id is None:
                continue
            old = current_distances.get(node_id)
            new = restored_distances.get(node_id)
            if old is not None and new is not None:
                avoided_distance += max(0.0, old - new)
        recovered_residential = sorted(set(restored_residential) - set(current_residential))
        recovered_facilities = sorted(set(restored_facilities) - set(current_facilities))
        remaining = sorted(
            sid
            for sid, value in restored_overrides.items()
            if value.get("closed")
        )
        current_pct = self._access_percent(current_count, all_destinations)
        restored_pct = self._access_percent(restored_count, all_destinations)
        delta = (
            round(restored_pct - current_pct, 2)
            if current_pct is not None and restored_pct is not None
            else None
        )
        name = str(segment.get("name", segment_id))
        category = parse_vehicle_category(vehicle)
        explanation = (
            f"Restoring {name} ({segment_id}) in {scenario} for {category.value} "
            f"reconnects {len(recovered_residential)} mapped residential access "
            f"point(s) and {len(recovered_facilities)} facility/facilities. "
            f"Mapped destination accessibility changes by "
            f"{delta if delta is not None else 'an unavailable'} percentage points."
        )
        return RoadRestorationResult(
            segment_id=segment_id,
            road_name=name,
            vehicle=category.value,
            scenario=scenario,
            previously_restricted=True,
            previous_accessibility_percent=current_pct,
            restored_accessibility_percent=restored_pct,
            accessibility_change_percentage_points=delta,
            newly_reconnected_residential_ids=recovered_residential,
            newly_reconnected_facility_ids=recovered_facilities,
            avoided_additional_distance_m=round(avoided_distance, 2),
            remaining_restricted_segment_ids=remaining,
            explanation=explanation,
        )

    def simulate_road_restoration(
        self,
        segment_id: str,
        *,
        scenario: str = "heavy_rain",
        origin_node_id: str = "N-001",
        vehicle: VehicleCategory | str = VehicleCategory.AMBULANCE,
        policy: RoutingPolicy | str = RoutingPolicy.VEHICLE_AWARE,
        custom_closed_segment_ids: Collection[str] = (),
        scenario_overrides: Mapping[str, Any] | Sequence[Mapping[str, Any]] | None = None,
    ) -> RoadRestorationResult:
        if segment_id not in self._segments:
            raise RoutingError(
                f"Unknown road segment ID '{segment_id}'.",
                code="segment_not_found",
                details={"segment_id": segment_id},
            )
        states, overrides = self._scenario_overrides(
            scenario,
            custom_closed_segment_ids=custom_closed_segment_ids,
            scenario_overrides=scenario_overrides,
        )
        if not states.get(segment_id, {}).get("closed") and not overrides.get(
            segment_id, {}
        ).get("closed"):
            raise InvalidScenarioError(
                f"Road {segment_id} is not restricted in scenario '{scenario}'.",
                details={"segment_id": segment_id, "scenario": scenario},
            )
        return self._restoration_result(
            segment_id,
            origin_node_id=origin_node_id,
            vehicle=vehicle,
            scenario=scenario,
            policy=policy,
            overrides=overrides,
        )

    def rank_restoration_candidates(
        self,
        *,
        scenario: str = "heavy_rain",
        origin_node_id: str = "N-001",
        vehicle: VehicleCategory | str = VehicleCategory.AMBULANCE,
        policy: RoutingPolicy | str = RoutingPolicy.VEHICLE_AWARE,
        objective: str = "destinations",
        custom_closed_segment_ids: Collection[str] = (),
        scenario_overrides: Mapping[str, Any] | Sequence[Mapping[str, Any]] | None = None,
    ) -> list[RoadRestorationResult]:
        supported_objectives = {"residential", "facilities", "destinations", "detour"}
        if objective not in supported_objectives:
            raise ValueError(f"objective must be one of {sorted(supported_objectives)}.")
        states, overrides = self._scenario_overrides(
            scenario,
            custom_closed_segment_ids=custom_closed_segment_ids,
            scenario_overrides=scenario_overrides,
        )
        candidate_ids = {
            sid
            for sid, state in states.items()
            if state.get("closed") and state.get("is_simulated")
        }
        candidate_ids.update(
            sid for sid, override in overrides.items() if override.get("closed")
        )
        candidates = sorted(
            sid
            for sid in candidate_ids
            if not self._segments[sid].get("is_closed_confirmed")
        )
        results = [
            self._restoration_result(
                sid,
                origin_node_id=origin_node_id,
                vehicle=vehicle,
                scenario=scenario,
                policy=policy,
                overrides=overrides,
            )
            for sid in sorted(set(candidates))
        ]

        def rank_key(item: RoadRestorationResult) -> tuple[Any, ...]:
            residential = len(item.newly_reconnected_residential_ids)
            facilities = len(item.newly_reconnected_facility_ids)
            destinations = residential + facilities
            detour = item.avoided_additional_distance_m or 0.0
            if objective == "residential":
                primary = residential
            elif objective == "facilities":
                primary = facilities
            elif objective == "detour":
                primary = detour
            else:
                primary = destinations
            return (-primary, -destinations, -detour, item.segment_id)

        return sorted(results, key=rank_key)

    def analyse_restoration_pairs(
        self,
        *,
        scenario: str = "heavy_rain",
        origin_node_id: str = "N-001",
        vehicle: VehicleCategory | str = VehicleCategory.AMBULANCE,
        policy: RoutingPolicy | str = RoutingPolicy.VEHICLE_AWARE,
        max_candidate_segments: int = MAX_RESTORATION_PAIR_CANDIDATES,
        max_combinations: int = MAX_RESTORATION_PAIRS,
        custom_closed_segment_ids: Collection[str] = (),
        scenario_overrides: Mapping[str, Any] | Sequence[Mapping[str, Any]] | None = None,
    ) -> dict[str, Any]:
        if (
            max_candidate_segments < 2
            or max_candidate_segments > MAX_RESTORATION_PAIR_CANDIDATES
            or max_combinations < 1
            or max_combinations > MAX_RESTORATION_PAIRS
        ):
            raise ValueError(
                "Pair analysis limits must be 2-12 candidates and 1-66 combinations."
            )
        states, overrides = self._scenario_overrides(
            scenario,
            custom_closed_segment_ids=custom_closed_segment_ids,
            scenario_overrides=scenario_overrides,
        )
        candidate_ids = {
            sid
            for sid, state in states.items()
            if state.get("closed") and state.get("is_simulated")
        }
        candidate_ids.update(
            sid for sid, override in overrides.items() if override.get("closed")
        )
        candidates = sorted(
            sid
            for sid in candidate_ids
            if not self._segments[sid].get("is_closed_confirmed")
        )
        selected = candidates[:max_candidate_segments]
        combinations = list(itertools.combinations(selected, 2))
        evaluated_combinations = combinations[:max_combinations]
        single_results = {
            sid: self._restoration_result(
                sid,
                origin_node_id=origin_node_id,
                vehicle=vehicle,
                scenario=scenario,
                policy=policy,
                overrides=overrides,
            )
            for sid in selected
        }
        baseline_graph, _ = self._filtered_graph(
            vehicle=vehicle, policy=policy, overrides=overrides
        )
        baseline_nodes = self._reachable(baseline_graph, origin_node_id)
        baseline_residential, baseline_facilities = self._destinations(baseline_nodes)
        pairs: list[dict[str, Any]] = []
        dependencies: list[dict[str, Any]] = []
        for first, second in evaluated_combinations:
            restored = {key: dict(value) for key, value in overrides.items()}
            for segment_id in (first, second):
                restored[segment_id] = {
                    "segment_id": segment_id,
                    "closed": False,
                    "restored_in_scenario": True,
                }
            combined_graph, _ = self._filtered_graph(
                vehicle=vehicle, policy=policy, overrides=restored
            )
            combined_nodes = self._reachable(combined_graph, origin_node_id)
            combined_residential, combined_facilities = self._destinations(combined_nodes)
            newly_residential = sorted(
                set(combined_residential) - set(baseline_residential)
            )
            newly_facilities = sorted(
                set(combined_facilities) - set(baseline_facilities)
            )
            record = {
                "segment_ids": [first, second],
                "newly_reconnected_residential_ids": newly_residential,
                "newly_reconnected_facility_ids": newly_facilities,
                "reconnected_destination_count": len(newly_residential)
                + len(newly_facilities),
                "individually_reconnected_counts": [
                    len(single_results[first].newly_reconnected_residential_ids)
                    + len(single_results[first].newly_reconnected_facility_ids),
                    len(single_results[second].newly_reconnected_residential_ids)
                    + len(single_results[second].newly_reconnected_facility_ids),
                ],
            }
            pairs.append(record)
            if record["reconnected_destination_count"] and not any(
                record["individually_reconnected_counts"]
            ):
                dependencies.append(record)
        complete = len(selected) == len(candidates) and len(evaluated_combinations) == len(combinations)
        pairs.sort(
            key=lambda record: (
                -record["reconnected_destination_count"],
                -len(record["newly_reconnected_facility_ids"]),
                -len(record["newly_reconnected_residential_ids"]),
                tuple(record["segment_ids"]),
            )
        )
        return {
            "scenario": scenario,
            "vehicle": parse_vehicle_category(vehicle).value,
            "candidate_segment_ids": selected,
            "evaluated_combination_count": len(evaluated_combinations),
            "possible_combinations_within_selected_candidates": len(combinations),
            "search_complete": complete,
            "search_coverage": (
                "complete"
                if complete
                else "bounded subset; not a global optimum guarantee"
            ),
            "restoration_pairs": pairs,
            "multi_road_dependencies": dependencies,
        }

    def analyse_health_access(
        self,
        *,
        vehicle: VehicleCategory | str = VehicleCategory.AMBULANCE,
        scenario: str = "normal",
        policy: RoutingPolicy | str = RoutingPolicy.VEHICLE_AWARE,
    ) -> dict[str, Any]:
        _, overrides = self._scenario_overrides(scenario)
        graph, _ = self._filtered_graph(
            vehicle=vehicle, policy=policy, overrides=overrides
        )
        health_facilities = sorted(
            fid
            for fid, props in self.facility_properties.items()
            if str(props.get("category", "")).lower()
            in {"health_centre", "health_center", "hospital", "clinic"}
        )
        health_nodes = {
            fid: self.facility_node_map[fid] for fid in health_facilities
        }
        if not health_nodes:
            return {
                "health_facility_ids": [],
                "health_to_residential": [],
                "residential_to_health": [],
                "limitations": ["No mapped health facility is present in the input."],
            }
        health_to_residential: list[dict[str, Any]] = []
        residential_to_health: list[dict[str, Any]] = []
        for facility_id, health_node in health_nodes.items():
            outward = self._distances(graph, health_node)
            inward = {
                str(source): float(nx.shortest_path_length(
                    graph, source, health_node, weight="length_m"
                ))
                for source in self.residential_node_map.values()
                if source in graph
                and nx.has_path(graph, source, health_node)
            }
            for residential_id, node_id in sorted(self.residential_node_map.items()):
                health_to_residential.append(
                    {
                        "health_facility_id": facility_id,
                        "residential_access_id": residential_id,
                        "reachable": node_id in outward,
                        "distance_m": round(outward[node_id], 2)
                        if node_id in outward
                        else None,
                    }
                )
                residential_to_health.append(
                    {
                        "health_facility_id": facility_id,
                        "residential_access_id": residential_id,
                        "reachable": node_id in inward,
                        "distance_m": round(inward[node_id], 2)
                        if node_id in inward
                        else None,
                    }
                )
        return {
            "vehicle": parse_vehicle_category(vehicle).value,
            "scenario": scenario,
            "health_facility_ids": health_facilities,
            "health_to_residential": health_to_residential,
            "residential_to_health": residential_to_health,
            "limitations": [
                "Directed reachability is evaluated independently in each direction.",
                "Distances describe the mapped synthetic road network, not travel time or clinical outcomes.",
            ],
        }

    def compare_vehicle_criticality(
        self,
        *,
        origin_node_id: str = "N-001",
        scenario: str = "normal",
        top: int = 5,
    ) -> dict[str, Any]:
        comparisons: dict[str, Any] = {}
        for vehicle in VehicleCategory:
            priorities = self.rank_critical_roads(
                origin_node_id=origin_node_id,
                vehicle=vehicle,
                scenario=scenario,
            )
            comparisons[vehicle.value] = {
                "top_road_priorities": [
                    item.model_dump(mode="json") for item in priorities[:top]
                ],
                "critical_segment_ids": [
                    item.segment_id
                    for item in priorities
                    if item.category == "critical"
                ],
                "newly_isolated_residential_ids": sorted(
                    {
                        rid
                        for item in priorities
                        for rid in item.affected_residential_ids
                    }
                ),
                "newly_inaccessible_facility_ids": sorted(
                    {
                        fid
                        for item in priorities
                        for fid in item.affected_facility_ids
                    }
                ),
            }
        return {"scenario": scenario, "vehicles": comparisons}

    def compare_scenario_criticality(
        self,
        *,
        origin_node_id: str = "N-001",
        vehicle: VehicleCategory | str = VehicleCategory.AMBULANCE,
        scenarios: Sequence[str] = (
            "normal",
            "light_rain",
            "moderate_rain",
            "heavy_rain",
            "extreme_rain",
            "bridge_closure",
        ),
    ) -> dict[str, Any]:
        per_scenario: dict[str, Any] = {}
        critical_sets: dict[str, set[str]] = {}
        for scenario in scenarios:
            priorities = self.rank_critical_roads(
                origin_node_id=origin_node_id,
                vehicle=vehicle,
                scenario=scenario,
                top=None,
            )
            critical = {
                item.segment_id
                for item in priorities
                if item.category == "critical"
            }
            critical_sets[scenario] = critical
            per_scenario[scenario] = {
                "critical_segment_ids": sorted(critical),
                "critical_road_count": len(critical),
                "top_five": [
                    item.model_dump(mode="json") for item in priorities[:5]
                ],
                "already_restricted_segment_ids": sorted(
                    sid
                    for sid, override in self._scenario_overrides(scenario)[1].items()
                    if override.get("closed")
                ),
            }
        baseline = critical_sets.get("normal", set())
        for scenario in scenarios:
            per_scenario[scenario]["newly_critical_vs_normal"] = sorted(
                critical_sets[scenario] - baseline
            )
        return {
            "vehicle": parse_vehicle_category(vehicle).value,
            "scenarios": per_scenario,
        }

    def export_geojson(
        self,
        output_dir: Path | str | None = None,
        *,
        origin_node_id: str = "N-001",
        vehicle: VehicleCategory | str = VehicleCategory.AMBULANCE,
        scenario: str = "normal",
        top: int = 5,
    ) -> dict[str, str]:
        destination = (
            Path(output_dir)
            if output_dir is not None
            else DEFAULT_DATASETS_DIR / "processed" / "infrastructure"
        )
        destination.mkdir(parents=True, exist_ok=True)
        priorities = self.rank_critical_roads(
            origin_node_id=origin_node_id,
            vehicle=vehicle,
            scenario=scenario,
            top=None,
        )
        summary = self.analyse_village(
            origin_node_id=origin_node_id,
            vehicle=vehicle,
            scenario=scenario,
            top=top,
        )
        centralities = {
            item.segment_id: item
            for item in self.calculate_edge_centrality()
        }
        structures = self.find_structural_bridges()
        bridge_ids = {item.segment_id for item in structures}
        outputs: dict[str, str] = {}

        def feature_collection(features: list[dict[str, Any]]) -> dict[str, Any]:
            return {"type": "FeatureCollection", "features": features}

        road_features: list[dict[str, Any]] = []
        for item in priorities:
            segment = self._segments[item.segment_id]
            props = item.model_dump(mode="json")
            props.update(
                {
                    "segment_id": item.segment_id,
                    "road_name": item.road_name,
                    "priority_category": item.category,
                    "is_structural_bridge": item.segment_id in bridge_ids,
                    "affected_residential_count": len(item.affected_residential_ids),
                    "affected_facility_count": len(item.affected_facility_ids),
                    "alternative_available": item.failure_result.alternative_connection_available,
                    "average_detour_m": item.failure_result.average_additional_distance_m,
                    "vehicle": parse_vehicle_category(vehicle).value,
                    "scenario": scenario,
                    "is_simulated": True,
                    "network_dependency": centralities[item.segment_id].edge_betweenness,
                    "explanation": item.explanation,
                }
            )
            road_features.append(
                {
                    "type": "Feature",
                    "geometry": {
                        "type": "LineString",
                        "coordinates": copy.deepcopy(segment.get("coordinates", [])),
                    },
                    "properties": props,
                }
            )
        junction_features = [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": list(item.coordinates)},
                "properties": item.model_dump(mode="json"),
            }
            for item in summary.critical_junctions
        ]
        bridge_features = [
            {
                "type": "Feature",
                "geometry": item.geometry,
                "properties": item.model_dump(mode="json"),
            }
            for item in structures
        ]
        isolated_ids = sorted(
            {
                rid
                for priority in priorities
                for rid in priority.affected_residential_ids
            }
        )
        isolated_features = [
            {
                "type": "Feature",
                "geometry": feature["geometry"],
                "properties": {
                    **feature["properties"],
                    "is_simulated": True,
                },
            }
            for feature in self.residential_fc.get("features", [])
            if str(feature["properties"]["id"]) in isolated_ids
        ]
        restorations = self.rank_restoration_candidates(
            scenario=scenario,
            origin_node_id=origin_node_id,
            vehicle=vehicle,
        )
        restoration_features = [
            {
                "type": "Feature",
                "geometry": {
                    "type": "LineString",
                    "coordinates": copy.deepcopy(
                        self._segments[item.segment_id].get("coordinates", [])
                    ),
                },
                "properties": item.model_dump(mode="json"),
            }
            for item in restorations
        ]
        export_map = {
            "critical_roads.geojson": feature_collection(
                [f for f in road_features if f["properties"]["priority_category"] == "critical"]
            ),
            "critical_junctions.geojson": feature_collection(junction_features),
            "structural_bridges.geojson": feature_collection(bridge_features),
            "vulnerability_overlay.geojson": feature_collection(road_features),
            "restoration_candidates.geojson": feature_collection(restoration_features),
            "isolated_destinations.geojson": feature_collection(isolated_features),
            "infrastructure_summary.json": {
                **summary.model_dump(mode="json"),
                "map_categories": MAP_CATEGORIES,
                "priority_weights": self.priority_weights,
                "priority_thresholds": self.priority_thresholds,
            },
            "road_priority_ranking.json": {
                "village_id": self.road_graph.village_id,
                "vehicle": parse_vehicle_category(vehicle).value,
                "scenario": scenario,
                "ranking": [item.model_dump(mode="json") for item in priorities],
            },
            "vehicle_comparison.json": self.compare_vehicle_criticality(
                origin_node_id=origin_node_id, scenario=scenario, top=top
            ),
            "scenario_comparison.json": self.compare_scenario_criticality(
                origin_node_id=origin_node_id,
                vehicle=vehicle,
                scenarios=("normal", scenario) if scenario != "normal" else ("normal", "heavy_rain", "extreme_rain"),
            ),
        }
        for filename, payload in export_map.items():
            path = destination / filename
            path.write_text(
                json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
                encoding="utf-8",
            )
            outputs[filename] = str(path)
        return outputs

    def benchmark(
        self,
        *,
        origin_node_id: str = "N-001",
        vehicle: VehicleCategory | str = VehicleCategory.AMBULANCE,
        scenario: str = "normal",
        repetitions: int = 3,
    ) -> dict[str, Any]:
        if repetitions < 1:
            raise ValueError("repetitions must be at least one.")
        timings: dict[str, list[float]] = {
            "physical_topology_and_bridges": [],
            "articulation_points": [],
            "edge_betweenness": [],
            "single_failure": [],
            "complete_road_ranking": [],
            "restoration_pair_analysis": [],
        }
        for _ in range(repetitions):
            start = time.perf_counter()
            self._build_physical_graph()
            self._find_graph_bridge_ids()
            timings["physical_topology_and_bridges"].append(time.perf_counter() - start)
            start = time.perf_counter()
            self.find_critical_junctions(origin_node_id=origin_node_id)
            timings["articulation_points"].append(time.perf_counter() - start)
            start = time.perf_counter()
            self.calculate_edge_centrality()
            timings["edge_betweenness"].append(time.perf_counter() - start)
            segment_id = sorted(self._segments)[0]
            start = time.perf_counter()
            self.analyse_segment_failure(
                segment_id,
                origin_node_id=origin_node_id,
                vehicle=vehicle,
                scenario=scenario,
            )
            timings["single_failure"].append(time.perf_counter() - start)
            start = time.perf_counter()
            self.rank_critical_roads(
                origin_node_id=origin_node_id, vehicle=vehicle, scenario=scenario
            )
            timings["complete_road_ranking"].append(time.perf_counter() - start)
            start = time.perf_counter()
            self.analyse_restoration_pairs(
                origin_node_id=origin_node_id, vehicle=vehicle, scenario="heavy_rain"
            )
            timings["restoration_pair_analysis"].append(time.perf_counter() - start)
        summaries = {
            name: {
                "mean_ms": round(statistics.mean(values) * 1000, 3),
                "median_ms": round(statistics.median(values) * 1000, 3),
                "samples_ms": [round(value * 1000, 3) for value in values],
            }
            for name, values in timings.items()
        }
        closed_candidate_count = min(
            MAX_RESTORATION_PAIR_CANDIDATES,
            sum(
                bool(state.get("closed") and state.get("is_simulated"))
                for state in self._scenario_overrides("heavy_rain")[0].values()
            ),
        )
        return {
            "graph_nodes": self.road_graph.node_count,
            "directed_edges": self.road_graph.edge_count,
            "physical_segments": self.physical_segment_count,
            "residential_destinations": len(self.residential_node_map),
            "essential_facilities": len(self.facility_node_map),
            "candidate_restoration_pairs": closed_candidate_count
            * (closed_candidate_count - 1)
            // 2,
            "repetitions": repetitions,
            "measurements": summaries,
            "limitations": [
                "Measurements apply only to this synthetic pilot graph and current runtime.",
                "Pair analysis is bounded by the default 12-candidate limit.",
            ],
        }
