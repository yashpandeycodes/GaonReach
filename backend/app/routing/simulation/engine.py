"""Main MonsoonSimulator engine composing Phase 3-5 routing primitives."""

from __future__ import annotations

import itertools
from datetime import datetime
from pathlib import Path
from typing import Any, Collection, Mapping, Sequence

from ..alternatives import calculate_alternative_routes
from ..constants import VehicleCategory
from ..dataset_loader import load_complete_network
from ..exceptions import InvalidNetworkError, InvalidScenarioError, RoutingError
from ..graph_builder import RoadGraphBuilder, VillageRoadGraph
from ..handover import find_handover_point, load_handover_candidates
from ..interfaces import VehicleSuitabilityAssessment
from ..routing_policy import RoutingPolicy, parse_routing_policy
from ..vehicle_profiles import (
    VehicleProfile,
    load_vehicle_profiles,
    parse_vehicle_category,
)
from ..vehicle_routing import calculate_vehicle_route
from .accessibility_metrics import compute_accessibility_metrics
from .comparison import compare_baseline_and_simulated_routes
from .explanations import build_simulation_explanations
from .export import build_simulation_map_overlays
from .models import (
    SIMULATION_LIMITATIONS,
    MonsoonSimulationRequest,
)
from .network_impact import compute_village_network_impact
from .overrides import build_scenario_segment_states
from .scenario_loader import load_scenario_definition, load_simulation_config

DEFAULT_DEMO_REFERENCE_TIME = datetime.fromisoformat("2026-12-30T10:00:00+05:30")


class MonsoonSimulator:
    """Stateless, non-destructive Monsoon Reachability Simulator."""

    def __init__(
        self,
        road_graph: VillageRoadGraph,
        *,
        facilities_fc: Mapping[str, Any] | None = None,
        residential_fc: Mapping[str, Any] | None = None,
        handover_candidates: Sequence[Mapping[str, Any]] | None = None,
        sim_config: dict[str, Any] | None = None,
        scenarios_dir: Path | str | None = None,
        profile_registry: Mapping[VehicleCategory, VehicleProfile] | None = None,
    ) -> None:
        self._road_graph = road_graph
        self._facilities = list((facilities_fc or {}).get("features", []))
        self._residential = list((residential_fc or {}).get("features", []))
        self._handover_candidates = (
            list(handover_candidates)
            if handover_candidates is not None
            else load_handover_candidates()
        )
        self._sim_config = sim_config or load_simulation_config(scenarios_dir)
        self._scenarios_dir = scenarios_dir
        self._profiles = dict(profile_registry or load_vehicle_profiles())
        self._counter = itertools.count(1)

    @classmethod
    def from_dataset(cls, data_dir: Path | str | None = None) -> MonsoonSimulator:
        """Load complete Phase 1 village network and scenario configuration."""
        net = load_complete_network(data_dir)
        graph = RoadGraphBuilder().build_from_geojson(net)
        scenarios_dir = (Path(data_dir) / "scenarios") if data_dir is not None else None
        hc_path = (
            Path(data_dir) / "synthetic" / "handover_candidates.json"
            if data_dir is not None
            else None
        )
        return cls(
            graph,
            facilities_fc=net["facilities"],
            residential_fc=net["residential_access"],
            handover_candidates=load_handover_candidates(hc_path),
            scenarios_dir=scenarios_dir,
        )

    @classmethod
    def from_network_data(
        cls,
        road_graph: VillageRoadGraph,
        *,
        facilities_fc: Mapping[str, Any] | None = None,
        residential_fc: Mapping[str, Any] | None = None,
        handover_candidates: Sequence[Mapping[str, Any]] | None = None,
    ) -> MonsoonSimulator:
        """Construct simulator from in-memory graph & GeoJSON supplied by Member 2."""
        return cls(
            road_graph,
            facilities_fc=facilities_fc,
            residential_fc=residential_fc,
            handover_candidates=handover_candidates,
        )

    @property
    def road_graph(self) -> VillageRoadGraph:
        return self._road_graph

    def simulate(
        self,
        *,
        origin_node_id: str,
        destination_node_id: str,
        vehicle: VehicleCategory | str = VehicleCategory.AMBULANCE,
        scenario: str = "heavy_rain",
        rainfall_intensity: float | None = None,
        policy: RoutingPolicy | str = RoutingPolicy.VEHICLE_AWARE,
        assessments: Sequence[VehicleSuitabilityAssessment | Mapping[str, Any]] | None = None,
        excluded_segment_ids: Collection[str] = (),
        custom_overrides: Sequence[Mapping[str, Any]] = (),
        include_alternatives: bool = True,
        include_handover: bool = True,
        include_network_impact: bool = True,
        max_alternatives: int = 3,
        village_id: str = "V-001",
        reference_time: datetime | None = DEFAULT_DEMO_REFERENCE_TIME,
    ) -> dict[str, Any]:
        """Run a non-destructive scenario simulation and compare against baseline."""
        if village_id != self._road_graph.village_id:
            raise InvalidScenarioError(
                f"Unknown village_id '{village_id}' (expected '{self._road_graph.village_id}').",
                details={"village_id": village_id},
            )

        req = MonsoonSimulationRequest(
            village_id=village_id,
            origin_node_id=origin_node_id,
            destination_node_id=destination_node_id,
            vehicle=parse_vehicle_category(vehicle),
            scenario=scenario,
            rainfall_intensity=rainfall_intensity,
            policy=parse_routing_policy(policy),
            excluded_segment_ids=list(excluded_segment_ids),
            custom_overrides=[dict(o) for o in custom_overrides],
            include_alternatives=include_alternatives,
            include_handover=include_handover,
            include_network_impact=include_network_impact,
            max_alternatives=max_alternatives,
        )

        if self._road_graph.node_count == 0:
            raise InvalidNetworkError("Cannot simulate on an empty road network.")
        if req.origin_node_id not in self._road_graph.graph:
            raise RoutingError(f"Origin node '{req.origin_node_id}' does not exist.", code="node_not_found")
        if req.destination_node_id not in self._road_graph.graph:
            raise RoutingError(f"Destination node '{req.destination_node_id}' does not exist.", code="node_not_found")

        scenario_def = load_scenario_definition(
            req.scenario,
            scenarios_dir=self._scenarios_dir,
            sim_config=self._sim_config,
        )
        eff_intensity = (
            float(req.rainfall_intensity)
            if req.rainfall_intensity is not None
            else float(scenario_def.get("severity_index", 0.0))
        )

        segment_states, routing_overrides = build_scenario_segment_states(
            self._road_graph,
            scenario_def=scenario_def,
            sim_config=self._sim_config,
            rainfall_intensity=eff_intensity,
            excluded_segment_ids=req.excluded_segment_ids,
            custom_overrides=req.custom_overrides,
        )

        profile = self._profiles[req.vehicle]

        # A. Baseline calculations
        if req.include_alternatives:
            base_bundle = calculate_alternative_routes(
                self._road_graph,
                req.origin_node_id,
                req.destination_node_id,
                vehicle=req.vehicle,
                assessments=assessments,
                policy=req.policy,
                max_alternatives=req.max_alternatives,
                reference_time=reference_time,
                vehicle_profile=profile,
            )
            baseline_route = base_bundle["primary_route"]
            baseline_alts = base_bundle["alternatives"]
        else:
            baseline_route = calculate_vehicle_route(
                self._road_graph,
                req.origin_node_id,
                req.destination_node_id,
                vehicle=req.vehicle,
                policy=req.policy,
                assessments=assessments,
                reference_time=reference_time,
                vehicle_profile=profile,
            )
            baseline_alts = []

        # B. Simulated calculations (strictly isolated via routing_overrides)
        if req.include_alternatives:
            sim_bundle = calculate_alternative_routes(
                self._road_graph,
                req.origin_node_id,
                req.destination_node_id,
                vehicle=req.vehicle,
                assessments=assessments,
                policy=req.policy,
                max_alternatives=req.max_alternatives,
                scenario_overrides=routing_overrides,
                reference_time=reference_time,
                vehicle_profile=profile,
            )
            simulated_route = sim_bundle["primary_route"]
            simulated_alts = sim_bundle["alternatives"]
            sim_search_meta = sim_bundle["search_metadata"]
        else:
            simulated_route = calculate_vehicle_route(
                self._road_graph,
                req.origin_node_id,
                req.destination_node_id,
                vehicle=req.vehicle,
                policy=req.policy,
                assessments=assessments,
                scenario_overrides=routing_overrides,
                reference_time=reference_time,
                vehicle_profile=profile,
            )
            simulated_alts = []
            sim_search_meta = None

        route_comp = compare_baseline_and_simulated_routes(
            baseline_route=baseline_route,
            simulated_route=simulated_route,
        )

        network_impact = (
            compute_village_network_impact(
                self._road_graph,
                origin_node_id=req.origin_node_id,
                profile=profile,
                policy=req.policy,
                assessments=assessments,
                scenario_overrides=routing_overrides,
                facility_features=self._facilities,
                residential_features=self._residential,
                handover_candidates=self._handover_candidates,
                reference_time=reference_time,
            )
            if req.include_network_impact
            else None
        )

        handover = (
            find_handover_point(
                self._road_graph,
                req.origin_node_id,
                req.destination_node_id,
                vehicle=req.vehicle,
                assessments=assessments,
                policy=req.policy,
                handover_candidates=self._handover_candidates,
                scenario_overrides=routing_overrides,
                reference_time=reference_time,
                vehicle_profile=profile,
            )
            if req.include_handover and simulated_route["status"] == "no_supported_route"
            else None
        )

        affected_ids = sorted(
            sid for sid, st in segment_states.items() if st.get("is_simulated")
        )
        closed_ids = sorted(
            sid for sid, st in segment_states.items() if st.get("closed")
        )

        metrics = (
            compute_accessibility_metrics(
                baseline_reach=network_impact["baseline_reachability"],
                simulated_reach=network_impact["simulated_reachability"],
                total_residential=len(self._residential),
                total_facilities=len(self._facilities),
                total_physical_segments=self._road_graph.physical_segment_count,
                restricted_physical_segments=len(closed_ids),
                baseline_distance_m=route_comp["baseline_distance_m"],
                simulated_distance_m=route_comp["simulated_distance_m"],
            )
            if network_impact
            else {}
        )

        segment_names = {
            str(s["segment_id"]): str(s.get("name", s["segment_id"]))
            for s in self._road_graph.get_physical_segments()
        }
        explanations, reason_codes = build_simulation_explanations(
            scenario_name=str(scenario_def.get("name", req.scenario)),
            rainfall_intensity=eff_intensity,
            vehicle=req.vehicle.value,
            segment_states=segment_states,
            segment_names=segment_names,
            route_comparison=route_comp,
            network_impact=network_impact,
            handover=handover,
        )

        map_overlays = build_simulation_map_overlays(
            self._road_graph,
            scenario_id=str(scenario_def.get("scenario_id", "SC-SIM")),
            baseline_route=baseline_route,
            simulated_route=simulated_route,
            baseline_alternatives=baseline_alts,
            simulated_alternatives=simulated_alts,
            segment_states=segment_states,
            network_impact=network_impact,
            handover=handover,
            facility_features=self._facilities,
            residential_features=self._residential,
        )

        sim_id = f"SIM-{next(self._counter):03d}"
        return {
            "simulation_id": sim_id,
            "village_id": req.village_id,
            "is_simulation": True,
            "provenance": "simulated",
            "scenario": req.scenario,
            "scenario_id": scenario_def.get("scenario_id"),
            "scenario_name": scenario_def.get("name"),
            "rainfall_intensity": eff_intensity,
            "vehicle": req.vehicle.value,
            "policy": req.policy.value,
            "origin_node_id": req.origin_node_id,
            "destination_node_id": req.destination_node_id,
            "baseline": {
                "route": baseline_route,
                "alternatives": baseline_alts,
                "accessible_households": (
                    len(network_impact["baseline_reachability"]["reachable_residential_ids"])
                    if network_impact
                    else None
                ),
                "accessible_facilities": (
                    len(network_impact["baseline_reachability"]["reachable_facility_ids"])
                    if network_impact
                    else None
                ),
            },
            "simulated": {
                "route": simulated_route,
                "alternatives": simulated_alts,
                "search_metadata": sim_search_meta,
                "accessible_households": (
                    len(network_impact["simulated_reachability"]["reachable_residential_ids"])
                    if network_impact
                    else None
                ),
                "accessible_facilities": (
                    len(network_impact["simulated_reachability"]["reachable_facility_ids"])
                    if network_impact
                    else None
                ),
            },
            "impact": {
                "affected_segment_ids": affected_ids,
                "closed_segment_ids": closed_ids,
                "newly_isolated_households": (
                    network_impact["newly_isolated_residential_ids"]
                    if network_impact
                    else []
                ),
                "newly_inaccessible_facilities": (
                    network_impact["newly_inaccessible_facility_ids"]
                    if network_impact
                    else []
                ),
                "additional_distance_m": route_comp["additional_distance_m"],
                "distance_increase_percent": route_comp["distance_increase_percent"],
                "accessibility_change_percentage_points": metrics.get(
                    "accessibility_change_percentage_points"
                ),
                "isolated_clusters": (
                    network_impact["isolated_clusters"] if network_impact else []
                ),
                "facility_impact": (
                    network_impact["facility_impact"] if network_impact else []
                ),
            },
            "route_comparison": route_comp,
            "accessibility_metrics": metrics,
            "segment_states": segment_states,
            "handover": handover,
            "map_overlays": map_overlays,
            "explanations": explanations,
            "reason_codes": reason_codes,
            "limitations": list(SIMULATION_LIMITATIONS),
        }

    def simulate_custom_closures(
        self,
        *,
        origin_node_id: str,
        destination_node_id: str,
        vehicle: VehicleCategory | str = VehicleCategory.AMBULANCE,
        closed_segment_ids: Collection[str],
        policy: RoutingPolicy | str = RoutingPolicy.VEHICLE_AWARE,
        assessments: Sequence[VehicleSuitabilityAssessment | Mapping[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Simulate one or more custom temporary road closures."""
        return self.simulate(
            origin_node_id=origin_node_id,
            destination_node_id=destination_node_id,
            vehicle=vehicle,
            scenario="custom_closure",
            rainfall_intensity=0.0,
            policy=policy,
            assessments=assessments,
            excluded_segment_ids=closed_segment_ids,
        )

    def compare_scenarios(
        self,
        *,
        origin_node_id: str,
        destination_node_id: str,
        vehicle: VehicleCategory | str = VehicleCategory.AMBULANCE,
        scenarios: Sequence[tuple[str, float | None]] = (
            ("normal", 0.0),
            ("light_rain", 25.0),
            ("moderate_rain", 50.0),
            ("heavy_rain", 75.0),
            ("extreme_rain", 100.0),
        ),
        policy: RoutingPolicy | str = RoutingPolicy.VEHICLE_AWARE,
        assessments: Sequence[VehicleSuitabilityAssessment | Mapping[str, Any]] | None = None,
    ) -> list[dict[str, Any]]:
        """Run the same origin/destination/vehicle across multiple scenarios/intensities."""
        rows: list[dict[str, Any]] = []
        for sc_name, intensity in scenarios:
            res = self.simulate(
                origin_node_id=origin_node_id,
                destination_node_id=destination_node_id,
                vehicle=vehicle,
                scenario=sc_name,
                rainfall_intensity=intensity,
                policy=policy,
                assessments=assessments,
            )
            sim_route = res["simulated"]["route"]
            rows.append(
                {
                    "scenario": sc_name,
                    "rainfall_intensity": res["rainfall_intensity"],
                    "affected_road_count": len(res["impact"]["affected_segment_ids"]),
                    "closed_road_count": len(res["impact"]["closed_segment_ids"]),
                    "accessible_households": res["simulated"]["accessible_households"],
                    "accessible_facilities": res["simulated"]["accessible_facilities"],
                    "route_status": sim_route["status"],
                    "route_distance_m": sim_route["total_distance_m"],
                    "rerouted": res["route_comparison"]["rerouted"],
                    "handover_status": (
                        res["handover"]["status"] if res["handover"] else "not_required"
                    ),
                    "result": res,
                }
            )
        return rows

    def compare_vehicle_accessibility(
        self,
        *,
        origin_node_id: str,
        destination_node_id: str,
        scenario: str = "heavy_rain",
        rainfall_intensity: float | None = 75.0,
        vehicles: Sequence[VehicleCategory | str] = (
            VehicleCategory.TWO_WHEELER,
            VehicleCategory.CAR,
            VehicleCategory.AMBULANCE,
            VehicleCategory.FIRE_TRUCK,
        ),
        policy: RoutingPolicy | str = RoutingPolicy.VEHICLE_AWARE,
        assessments: Sequence[VehicleSuitabilityAssessment | Mapping[str, Any]] | None = None,
    ) -> list[dict[str, Any]]:
        """Compare all vehicles under identical baseline and simulated conditions."""
        rows: list[dict[str, Any]] = []
        for veh in vehicles:
            res = self.simulate(
                origin_node_id=origin_node_id,
                destination_node_id=destination_node_id,
                vehicle=veh,
                scenario=scenario,
                rainfall_intensity=rainfall_intensity,
                policy=policy,
                assessments=assessments,
            )
            rows.append(
                {
                    "vehicle": res["vehicle"],
                    "baseline_route_status": res["baseline"]["route"]["status"],
                    "simulated_route_status": res["simulated"]["route"]["status"],
                    "baseline_distance_m": res["baseline"]["route"]["total_distance_m"],
                    "simulated_distance_m": res["simulated"]["route"]["total_distance_m"],
                    "baseline_households": res["baseline"]["accessible_households"],
                    "simulated_households": res["simulated"]["accessible_households"],
                    "baseline_facilities": res["baseline"]["accessible_facilities"],
                    "simulated_facilities": res["simulated"]["accessible_facilities"],
                    "simulated_alternatives_count": len(res["simulated"]["alternatives"]),
                    "result": res,
                }
            )
        return rows

    def analyse_village_impact(
        self,
        *,
        origin_node_id: str = "N-001",
        vehicle: VehicleCategory | str = VehicleCategory.AMBULANCE,
        scenario: str = "heavy_rain",
        rainfall_intensity: float | None = None,
        excluded_segment_ids: Collection[str] = (),
    ) -> dict[str, Any]:
        """Convenience wrapper for village-wide accessibility impact from an origin."""
        return self.simulate(
            origin_node_id=origin_node_id,
            destination_node_id=origin_node_id,
            vehicle=vehicle,
            scenario=scenario,
            rainfall_intensity=rainfall_intensity,
            excluded_segment_ids=excluded_segment_ids,
            include_alternatives=False,
            include_handover=False,
            include_network_impact=True,
        )

    def export_geojson(self, simulation_result: Mapping[str, Any]) -> dict[str, Any]:
        """Return the frontend-ready GeoJSON overlays from a simulation result."""
        return dict(simulation_result["map_overlays"])
