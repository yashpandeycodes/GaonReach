"""Public standalone RoutingEngine facade for Member 2 and preview integration.

Does not depend on FastAPI or a live database. Maintains no global mutable state.
Loads the graph once on construction and keeps it immutable across requests.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Collection, Sequence

from .access_boundary import detect_access_boundary
from .accessibility_analysis import analyse_accessibility as _analyse_accessibility
from .alternatives import calculate_alternative_routes as _calculate_alternative_routes
from .constants import SimulationScenario, VehicleCategory
from .exceptions import InvalidCoordinateError
from .graph_builder import (
    VillageRoadGraph,
    build_graph_from_dataset,
    build_road_graph,
)
from .graph_validation import compute_graph_statistics, validate_road_graph
from .handover import find_handover_point as _find_handover_point
from .interfaces import (
    AlternativeRoute,
    GeoJSONLineString,
    GeoJSONPoint,
    HandoverPointResult,
    NearestSegmentMatch,
    NoSupportedRouteResponse,
    RoadNode,
    RoadSegment,
    RouteCalculationRequest,
    RouteCalculationResponse,
    VehicleSuitabilityAssessment,
)
from .reachability import analyze_reachability as _analyze_reachability
from .route_comparison import compare_routes as _compare_routes
from .route_comparison import compare_vehicles as _compare_vehicles
from .route_diversity import DiversityConfig
from .route_serialization import to_frontend_route_overlay
from .routing_policy import CostWeightsConfig, RoutingPolicy
from .shortest_path import calculate_shortest_path
from .spatial_matching import (
    DEFAULT_MAX_SNAP_DISTANCE_M,
    find_nearest_node,
    find_nearest_segment,
    snap_location_to_network,
)
from .vehicle_profiles import VehicleProfile
from .vehicle_routing import calculate_vehicle_route


class RoutingEngine:
    """Reusable Phase 3 graph & shortest-path routing engine."""

    def __init__(self, road_graph: VillageRoadGraph) -> None:
        self._road_graph = road_graph

    @classmethod
    def from_dataset(cls, data_dir: Path | str | None = None) -> RoutingEngine:
        """Load the Phase 1 pilot village dataset and build its routing graph once."""
        return cls(build_graph_from_dataset(data_dir))

    @classmethod
    def from_nodes_and_segments(
        cls,
        nodes: Sequence[RoadNode],
        segments: Sequence[RoadSegment],
        *,
        village_id: str = "unknown",
        village_name: str = "Custom Network",
        provenance: str = "unknown",
    ) -> RoutingEngine:
        """Construct a ``RoutingEngine`` from in-memory Phase 0 Pydantic models."""
        return cls(
            build_road_graph(
                nodes,
                segments,
                village_id=village_id,
                village_name=village_name,
                provenance=provenance,
            )
        )

    @property
    def road_graph(self) -> VillageRoadGraph:
        return self._road_graph

    def validate_graph(self) -> dict[str, Any]:
        """Validate graph topology and return structural diagnostics & stats."""
        return validate_road_graph(self._road_graph)

    def statistics(self) -> dict[str, Any]:
        """Return physical and directed graph counts without double-counting."""
        return compute_graph_statistics(self._road_graph)

    def find_nearest_node(
        self,
        coordinates: Sequence[float],
        *,
        max_distance_m: float | None = DEFAULT_MAX_SNAP_DISTANCE_M,
    ) -> dict[str, Any]:
        return find_nearest_node(
            self._road_graph, coordinates, max_distance_m=max_distance_m
        )

    def find_nearest_segment(
        self,
        coordinates: Sequence[float],
        *,
        max_distance_m: float | None = DEFAULT_MAX_SNAP_DISTANCE_M,
    ) -> dict[str, Any]:
        return find_nearest_segment(
            self._road_graph, coordinates, max_distance_m=max_distance_m
        )

    def snap_location(
        self,
        coordinates: Sequence[float],
        *,
        max_distance_m: float = DEFAULT_MAX_SNAP_DISTANCE_M,
    ) -> dict[str, Any]:
        return snap_location_to_network(
            self._road_graph, coordinates, max_distance_m=max_distance_m
        )

    def shortest_route(
        self,
        origin_node_id: str,
        destination_node_id: str,
        *,
        algorithm: str = "dijkstra",
        excluded_segment_ids: Collection[str] | None = None,
    ) -> dict[str, Any]:
        """Compute shortest-distance route by node IDs with optional exclusions."""
        return calculate_shortest_path(
            self._road_graph,
            origin_node_id,
            destination_node_id,
            algorithm=algorithm,
            excluded_segment_ids=excluded_segment_ids,
        )

    def shortest_route_by_coordinates(
        self,
        origin_coordinates: Sequence[float],
        destination_coordinates: Sequence[float],
        *,
        algorithm: str = "dijkstra",
        excluded_segment_ids: Collection[str] | None = None,
        max_snap_distance_m: float = DEFAULT_MAX_SNAP_DISTANCE_M,
    ) -> dict[str, Any]:
        """Snap WGS84 origin/destination coordinates and compute shortest path."""
        origin_snap = self.snap_location(
            origin_coordinates, max_distance_m=max_snap_distance_m
        )
        dest_snap = self.snap_location(
            destination_coordinates, max_distance_m=max_snap_distance_m
        )
        result = self.shortest_route(
            origin_snap["nearest_node_id"],
            dest_snap["nearest_node_id"],
            algorithm=algorithm,
            excluded_segment_ids=excluded_segment_ids,
        )
        result["origin_snap"] = origin_snap
        result["destination_snap"] = dest_snap
        return result

    def calculate_shortest_route(
        self,
        origin: GeoJSONPoint,
        destination: GeoJSONPoint,
        *,
        algorithm: str = "dijkstra",
        max_snap_distance_m: float = DEFAULT_MAX_SNAP_DISTANCE_M,
    ) -> RouteCalculationResponse | NoSupportedRouteResponse:
        """Phase 0 protocol-compatible coordinate routing returning Pydantic models.

        Note: Phase 3 produces a distance-only reference route; ``vehicle`` is
        set to ``car`` as a neutral schema placeholder with an explicit
        uncertainty flag indicating vehicle suitability is not yet applied.
        """
        now = datetime.now(timezone.utc)
        try:
            origin_snap = self.snap_location(
                origin.coordinates, max_distance_m=max_snap_distance_m
            )
            dest_snap = self.snap_location(
                destination.coordinates, max_distance_m=max_snap_distance_m
            )
        except InvalidCoordinateError as exc:
            return NoSupportedRouteResponse(
                vehicle=VehicleCategory.CAR,
                scenario=SimulationScenario.NORMAL,
                is_simulated=False,
                reason_code="snap_failed",
                message=exc.message,
                computed_at=now,
            )

        res = self.shortest_route(
            origin_snap["nearest_node_id"],
            dest_snap["nearest_node_id"],
            algorithm=algorithm,
        )
        if res["status"] != "route_found" or not res.get("geometry"):
            return NoSupportedRouteResponse(
                vehicle=VehicleCategory.CAR,
                scenario=SimulationScenario.NORMAL,
                is_simulated=False,
                reason_code="disconnected_network",
                message=res["explanation"],
                computed_at=now,
            )

        metrics = res["metrics"]
        uncertainty_flags = list(metrics.get("uncertainty_flags", [])) + [
            "distance_only_reference_route:vehicle_suitability_not_applied"
        ]

        return RouteCalculationResponse(
            status="route_found",
            vehicle=VehicleCategory.CAR,
            scenario=SimulationScenario.NORMAL,
            is_simulated=False,
            origin_snap=NearestSegmentMatch(
                segment_id=origin_snap["nearest_segment_id"],
                snapped_point=GeoJSONPoint(
                    coordinates=tuple(origin_snap["snapped_coordinates"])
                ),
                distance_m=origin_snap["snap_distance_m"],
                fraction_along_segment=origin_snap["fraction_along_segment"],
            ),
            destination_snap=NearestSegmentMatch(
                segment_id=dest_snap["nearest_segment_id"],
                snapped_point=GeoJSONPoint(
                    coordinates=tuple(dest_snap["snapped_coordinates"])
                ),
                distance_m=dest_snap["snap_distance_m"],
                fraction_along_segment=dest_snap["fraction_along_segment"],
            ),
            segment_ids=res["segment_ids"],
            geometry=GeoJSONLineString(
                coordinates=[tuple(pt) for pt in res["geometry"]["coordinates"]]
            ),
            total_distance_m=res["total_distance_m"],
            cost_score=res["routing_cost"],
            alternatives=[],
            condition_summary=metrics.get("road_type_distribution", {}),
            uncertainty_flags=uncertainty_flags,
            computed_at=now,
        )

    def to_frontend_overlay(
        self,
        route_result: dict[str, Any],
        *,
        route_id: str | None = None,
        label: str | None = None,
        role: str | None = None,
    ) -> dict[str, Any] | None:
        return to_frontend_route_overlay(
            route_result, route_id=route_id, label=label, role=role
        )

    def vehicle_route(
        self,
        origin_node_id: str,
        destination_node_id: str,
        *,
        vehicle: VehicleCategory | str = VehicleCategory.AMBULANCE,
        policy: RoutingPolicy | str = RoutingPolicy.VEHICLE_AWARE,
        assessments: Sequence[VehicleSuitabilityAssessment | dict[str, Any]] | None = None,
        excluded_segment_ids: Collection[str] | None = None,
        scenario_overrides: dict[str, Any] | Sequence[dict[str, Any]] | None = None,
        reference_time: datetime | None = None,
        algorithm: str = "dijkstra",
        vehicle_profile: VehicleProfile | None = None,
        cost_weights: CostWeightsConfig | None = None,
    ) -> dict[str, Any]:
        """Compute an explainable vehicle-aware route by node IDs."""
        return calculate_vehicle_route(
            self._road_graph,
            origin_node_id,
            destination_node_id,
            vehicle=vehicle,
            policy=policy,
            assessments=assessments,
            excluded_segment_ids=excluded_segment_ids,
            scenario_overrides=scenario_overrides,
            reference_time=reference_time,
            algorithm=algorithm,
            vehicle_profile=vehicle_profile,
            cost_weights=cost_weights,
        )

    def vehicle_route_by_coordinates(
        self,
        origin_coordinates: Sequence[float],
        destination_coordinates: Sequence[float],
        *,
        vehicle: VehicleCategory | str = VehicleCategory.AMBULANCE,
        policy: RoutingPolicy | str = RoutingPolicy.VEHICLE_AWARE,
        assessments: Sequence[VehicleSuitabilityAssessment | dict[str, Any]] | None = None,
        excluded_segment_ids: Collection[str] | None = None,
        scenario_overrides: dict[str, Any] | Sequence[dict[str, Any]] | None = None,
        reference_time: datetime | None = None,
        algorithm: str = "dijkstra",
        max_snap_distance_m: float = DEFAULT_MAX_SNAP_DISTANCE_M,
    ) -> dict[str, Any]:
        """Snap WGS84 coordinates and compute a vehicle-aware route."""
        origin_snap = self.snap_location(
            origin_coordinates, max_distance_m=max_snap_distance_m
        )
        dest_snap = self.snap_location(
            destination_coordinates, max_distance_m=max_snap_distance_m
        )
        res = self.vehicle_route(
            origin_snap["nearest_node_id"],
            dest_snap["nearest_node_id"],
            vehicle=vehicle,
            policy=policy,
            assessments=assessments,
            excluded_segment_ids=excluded_segment_ids,
            scenario_overrides=scenario_overrides,
            reference_time=reference_time,
            algorithm=algorithm,
        )
        res["origin_snap"] = origin_snap
        res["destination_snap"] = dest_snap
        return res

    def calculate_vehicle_route(
        self,
        request: RouteCalculationRequest,
        suitability: Sequence[VehicleSuitabilityAssessment] = (),
        *,
        policy: RoutingPolicy | str = RoutingPolicy.VEHICLE_AWARE,
    ) -> RouteCalculationResponse | NoSupportedRouteResponse:
        """Phase 0 protocol-compatible vehicle-aware routing returning Pydantic models."""
        now = datetime.now(timezone.utc)
        try:
            origin_snap = self.snap_location(request.origin.coordinates)
            dest_snap = self.snap_location(request.destination.coordinates)
        except InvalidCoordinateError as exc:
            return NoSupportedRouteResponse(
                vehicle=request.vehicle,
                scenario=request.scenario,
                is_simulated=request.scenario != SimulationScenario.NORMAL,
                reason_code="snap_failed",
                message=exc.message,
                computed_at=now,
            )

        res = self.vehicle_route(
            origin_snap["nearest_node_id"],
            dest_snap["nearest_node_id"],
            vehicle=request.vehicle,
            policy=policy,
            assessments=suitability,
            excluded_segment_ids=request.avoid_segment_ids,
            reference_time=request.requested_at,
        )
        if res["status"] != "route_found" or not res.get("geometry"):
            reason_map = {
                "disconnected_network": "disconnected_network",
                "confirmed_closures": "confirmed_closures",
                "scenario_disconnection": "confirmed_closures",
                "insufficient_evidence": "insufficient_evidence",
                "vehicle_unsuitable": "vehicle_unsuitable",
            }
            return NoSupportedRouteResponse(
                vehicle=request.vehicle,
                scenario=request.scenario,
                is_simulated=request.scenario != SimulationScenario.NORMAL,
                reason_code=reason_map.get(
                    res.get("no_route_reason", ""), "vehicle_unsuitable"
                ),  # type: ignore[arg-type]
                message=res["explanation"],
                blocking_segment_ids=[
                    item["segment_id"] for item in res.get("excluded_segments", [])
                ],
                computed_at=now,
            )

        metrics = res["metrics"]
        return RouteCalculationResponse(
            status="route_found",
            vehicle=request.vehicle,
            scenario=request.scenario,
            is_simulated=request.scenario != SimulationScenario.NORMAL,
            origin_snap=NearestSegmentMatch(
                segment_id=origin_snap["nearest_segment_id"],
                snapped_point=GeoJSONPoint(
                    coordinates=tuple(origin_snap["snapped_coordinates"])
                ),
                distance_m=origin_snap["snap_distance_m"],
                fraction_along_segment=origin_snap["fraction_along_segment"],
            ),
            destination_snap=NearestSegmentMatch(
                segment_id=dest_snap["nearest_segment_id"],
                snapped_point=GeoJSONPoint(
                    coordinates=tuple(dest_snap["snapped_coordinates"])
                ),
                distance_m=dest_snap["snap_distance_m"],
                fraction_along_segment=dest_snap["fraction_along_segment"],
            ),
            segment_ids=res["segment_ids"],
            geometry=GeoJSONLineString(
                coordinates=[tuple(pt) for pt in res["geometry"]["coordinates"]]
            ),
            total_distance_m=res["total_distance_m"],
            cost_score=res["routing_cost"],
            alternatives=[],
            condition_summary=metrics.get("road_type_distribution", {}),
            uncertainty_flags=res.get("uncertainty_flags", []),
            computed_at=now,
        )

    def compare_routes(
        self,
        origin_node_id: str,
        destination_node_id: str,
        *,
        vehicle: VehicleCategory | str = VehicleCategory.AMBULANCE,
        assessments: Sequence[VehicleSuitabilityAssessment | dict[str, Any]] | None = None,
        policy: RoutingPolicy | str = RoutingPolicy.VEHICLE_AWARE,
        excluded_segment_ids: Collection[str] | None = None,
        scenario_overrides: dict[str, Any] | Sequence[dict[str, Any]] | None = None,
        reference_time: datetime | None = None,
        algorithm: str = "dijkstra",
    ) -> dict[str, Any]:
        """Compare shortest-distance reference route against vehicle-aware route."""
        return _compare_routes(
            self._road_graph,
            origin_node_id,
            destination_node_id,
            vehicle=vehicle,
            assessments=assessments,
            policy=policy,
            excluded_segment_ids=excluded_segment_ids,
            scenario_overrides=scenario_overrides,
            reference_time=reference_time,
            algorithm=algorithm,
        )

    def compare_vehicles(
        self,
        origin_node_id: str,
        destination_node_id: str,
        *,
        vehicles: Sequence[VehicleCategory | str] = (
            VehicleCategory.TWO_WHEELER,
            VehicleCategory.CAR,
            VehicleCategory.AMBULANCE,
            VehicleCategory.FIRE_TRUCK,
        ),
        assessments: Sequence[VehicleSuitabilityAssessment | dict[str, Any]] | None = None,
        policy: RoutingPolicy | str = RoutingPolicy.VEHICLE_AWARE,
        excluded_segment_ids: Collection[str] | None = None,
        scenario_overrides: dict[str, Any] | Sequence[dict[str, Any]] | None = None,
        reference_time: datetime | None = None,
        algorithm: str = "dijkstra",
    ) -> list[dict[str, Any]]:
        """Compare all requested vehicles for the same origin and destination."""
        return _compare_vehicles(
            self._road_graph,
            origin_node_id,
            destination_node_id,
            vehicles=vehicles,
            assessments=assessments,
            policy=policy,
            excluded_segment_ids=excluded_segment_ids,
            scenario_overrides=scenario_overrides,
            reference_time=reference_time,
            algorithm=algorithm,
        )

    def alternative_routes(
        self,
        origin_node_id: str,
        destination_node_id: str,
        *,
        vehicle: VehicleCategory | str = VehicleCategory.AMBULANCE,
        assessments: Sequence[VehicleSuitabilityAssessment | dict[str, Any]] | None = None,
        policy: RoutingPolicy | str = RoutingPolicy.VEHICLE_AWARE,
        max_alternatives: int = 3,
        excluded_segment_ids: Collection[str] | None = None,
        scenario_overrides: dict[str, Any] | Sequence[dict[str, Any]] | None = None,
        reference_time: datetime | None = None,
        algorithm: str = "dijkstra",
        diversity_config: DiversityConfig | None = None,
    ) -> dict[str, Any]:
        """Compute primary vehicle-aware route plus diverse alternatives."""
        return _calculate_alternative_routes(
            self._road_graph,
            origin_node_id,
            destination_node_id,
            vehicle=vehicle,
            assessments=assessments,
            policy=policy,
            max_alternatives=max_alternatives,
            excluded_segment_ids=excluded_segment_ids,
            scenario_overrides=scenario_overrides,
            reference_time=reference_time,
            algorithm=algorithm,
            diversity_config=diversity_config,
        )

    def calculate_alternative_routes(
        self,
        request: RouteCalculationRequest,
        suitability: Sequence[VehicleSuitabilityAssessment] = (),
        *,
        policy: RoutingPolicy | str = RoutingPolicy.VEHICLE_AWARE,
    ) -> list[AlternativeRoute]:
        """Phase 0 protocol-compatible alternative route list."""
        try:
            origin_snap = self.snap_location(request.origin.coordinates)
            dest_snap = self.snap_location(request.destination.coordinates)
        except InvalidCoordinateError:
            return []

        bundle = self.alternative_routes(
            origin_snap["nearest_node_id"],
            dest_snap["nearest_node_id"],
            vehicle=request.vehicle,
            assessments=suitability,
            policy=policy,
            max_alternatives=request.max_alternatives,
            excluded_segment_ids=request.avoid_segment_ids,
            reference_time=request.requested_at,
        )
        return [
            AlternativeRoute(
                route_id=alt["route_id"],
                rank=alt["rank"],
                segment_ids=alt["segment_ids"],
                geometry=GeoJSONLineString(
                    coordinates=[tuple(pt) for pt in alt["geometry"]["coordinates"]]
                ),
                total_distance_m=alt["total_distance_m"],
                cost_score=alt["cost_score"],
                uncertainty_flags=alt.get("uncertainty_flags", []),
                similarity_ratio=alt.get("overlap_ratio"),
                explanation=alt.get("explanation"),
            )
            for alt in bundle["alternatives"]
        ]

    def reachable_network(
        self,
        origin_node_id: str,
        *,
        vehicle: VehicleCategory | str = VehicleCategory.AMBULANCE,
        assessments: Sequence[VehicleSuitabilityAssessment | dict[str, Any]] | None = None,
        policy: RoutingPolicy | str = RoutingPolicy.VEHICLE_AWARE,
        excluded_segment_ids: Collection[str] | None = None,
        scenario_overrides: dict[str, Any] | Sequence[dict[str, Any]] | None = None,
        reference_time: datetime | None = None,
    ) -> dict[str, Any]:
        """Compute vehicle-reachable nodes, segments, facilities, and residences."""
        return _analyze_reachability(
            self._road_graph,
            origin_node_id,
            vehicle=vehicle,
            assessments=assessments,
            policy=policy,
            excluded_segment_ids=excluded_segment_ids,
            scenario_overrides=scenario_overrides,
            reference_time=reference_time,
        )

    def access_boundary(
        self,
        origin_node_id: str,
        destination_node_id: str,
        *,
        vehicle: VehicleCategory | str = VehicleCategory.AMBULANCE,
        assessments: Sequence[VehicleSuitabilityAssessment | dict[str, Any]] | None = None,
        policy: RoutingPolicy | str = RoutingPolicy.VEHICLE_AWARE,
        excluded_segment_ids: Collection[str] | None = None,
        scenario_overrides: dict[str, Any] | Sequence[dict[str, Any]] | None = None,
        reference_time: datetime | None = None,
    ) -> dict[str, Any]:
        """Identify boundary edges separating reachable and blocked regions."""
        return detect_access_boundary(
            self._road_graph,
            origin_node_id,
            destination_node_id,
            vehicle=vehicle,
            assessments=assessments,
            policy=policy,
            excluded_segment_ids=excluded_segment_ids,
            scenario_overrides=scenario_overrides,
            reference_time=reference_time,
        )

    def find_handover_point(
        self,
        origin_node_id: str,
        destination_node_id: str,
        *,
        vehicle: VehicleCategory | str = VehicleCategory.AMBULANCE,
        assessments: Sequence[VehicleSuitabilityAssessment | dict[str, Any]] | None = None,
        policy: RoutingPolicy | str = RoutingPolicy.VEHICLE_AWARE,
        handover_candidates: Sequence[dict[str, Any]] | None = None,
        excluded_segment_ids: Collection[str] | None = None,
        scenario_overrides: dict[str, Any] | Sequence[dict[str, Any]] | None = None,
        reference_time: datetime | None = None,
        algorithm: str = "dijkstra",
    ) -> dict[str, Any]:
        """Evaluate emergency handover candidates when direct access is unavailable."""
        return _find_handover_point(
            self._road_graph,
            origin_node_id,
            destination_node_id,
            vehicle=vehicle,
            assessments=assessments,
            policy=policy,
            handover_candidates=handover_candidates,
            excluded_segment_ids=excluded_segment_ids,
            scenario_overrides=scenario_overrides,
            reference_time=reference_time,
            algorithm=algorithm,
        )

    def analyse_accessibility(
        self,
        origin_node_id: str,
        destination_node_id: str,
        *,
        vehicle: VehicleCategory | str = VehicleCategory.AMBULANCE,
        assessments: Sequence[VehicleSuitabilityAssessment | dict[str, Any]] | None = None,
        policy: RoutingPolicy | str = RoutingPolicy.VEHICLE_AWARE,
        max_alternatives: int = 3,
        excluded_segment_ids: Collection[str] | None = None,
        scenario_overrides: dict[str, Any] | Sequence[dict[str, Any]] | None = None,
        handover_candidates: Sequence[dict[str, Any]] | None = None,
        reference_time: datetime | None = None,
        algorithm: str = "dijkstra",
        diversity_config: DiversityConfig | None = None,
        include_reachability: bool = True,
    ) -> dict[str, Any]:
        """Combined Phase 5 accessibility, alternatives, boundary, and handover analysis."""
        return _analyse_accessibility(
            self._road_graph,
            origin_node_id,
            destination_node_id,
            vehicle=vehicle,
            assessments=assessments,
            policy=policy,
            max_alternatives=max_alternatives,
            excluded_segment_ids=excluded_segment_ids,
            scenario_overrides=scenario_overrides,
            handover_candidates=handover_candidates,
            reference_time=reference_time,
            algorithm=algorithm,
            diversity_config=diversity_config,
            include_reachability=include_reachability,
        )
