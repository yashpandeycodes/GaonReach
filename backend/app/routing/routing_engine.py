"""Public standalone RoutingEngine facade for Member 2 and preview integration.

Does not depend on FastAPI or a live database. Maintains no global mutable state.
Loads the graph once on construction and keeps it immutable across requests.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Collection, Sequence

from .constants import SimulationScenario, VehicleCategory
from .exceptions import InvalidCoordinateError
from .graph_builder import (
    VillageRoadGraph,
    build_graph_from_dataset,
    build_road_graph,
)
from .graph_validation import compute_graph_statistics, validate_road_graph
from .interfaces import (
    GeoJSONLineString,
    GeoJSONPoint,
    NearestSegmentMatch,
    NoSupportedRouteResponse,
    RoadNode,
    RoadSegment,
    RouteCalculationResponse,
)
from .route_serialization import to_frontend_route_overlay
from .shortest_path import calculate_shortest_path
from .spatial_matching import (
    DEFAULT_MAX_SNAP_DISTANCE_M,
    find_nearest_node,
    find_nearest_segment,
    snap_location_to_network,
)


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
    ) -> dict[str, Any] | None:
        return to_frontend_route_overlay(route_result, route_id=route_id, label=label)
