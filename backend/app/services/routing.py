"""Service-layer orchestration for Phase 7 GIS routing, handover, and Monsoon Simulation."""

from __future__ import annotations

import asyncio
import math
import uuid
from collections.abc import Callable
from typing import Any

import anyio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.core.exceptions import (
    BadRequestError,
    ErrorCode,
    ForbiddenError,
    NotFoundError,
    ServiceUnavailableError,
    UnauthenticatedError,
)
from app.database.session import session_scope
from app.integrations.routing_adapter import (
    LoadedRoutingBundle,
    ScenarioDefinitionRecord,
    build_member4_network_payload,
    build_member4_suitability_dicts,
    load_authoritative_scenarios,
    load_routing_bundle,
    normalize_handover_output,
    normalize_route_outcome,
    normalize_simulation_output,
)
from app.models.enums import (
    DataProvenance,
    ProfileStatus,
    RoutingOutcome,
    SimulationScenarioType,
    UserRole,
)
from app.repositories.routing import RoutingRepository, VillageRoutingBundle
from app.schemas.routing import (
    HandoverPointResult,
    HandoverRequest,
    RouteCalculateRequest,
    RouteCalculateResult,
    RouteEndpointRef,
)
from app.schemas.simulations import (
    PublicScenarioType,
    ScenarioListPayload,
    SimulationRequest,
    SimulationResult,
)
from app.services.auth import AuthenticatedUser
from app.services.village import VillageService

_PRIVILEGED_ROLES = frozenset({UserRole.EMERGENCY_RESPONDER, UserRole.ADMINISTRATOR})
RoutingLoader = Callable[[], LoadedRoutingBundle]

_PUBLIC_TYPE_TO_DEFAULT_DB: dict[PublicScenarioType, tuple[str, SimulationScenarioType]] = {
    "normal": ("normal", SimulationScenarioType.NORMAL),
    "heavy_rain": ("heavy_rain", SimulationScenarioType.HEAVY_RAIN),
    "waterlogging": ("localized_waterlogging", SimulationScenarioType.WATERLOGGING),
    "custom_closure": ("custom_closure", SimulationScenarioType.CUSTOM_CLOSURE),
}


def _geodesic_sq_dist(p1: list[float], p2: list[float]) -> float:
    return (p1[0] - p2[0]) ** 2 + (p1[1] - p2[1]) ** 2


class RoutingService:
    """Authoritative DB-backed orchestration for Member 4 routing and simulation."""

    def __init__(
        self,
        *,
        settings: Settings,
        routing_repo: RoutingRepository | None = None,
        village_service: VillageService | None = None,
        routing_loader: RoutingLoader | None = None,
    ) -> None:
        self._settings = settings
        self._repo = routing_repo or RoutingRepository()
        self._village_service = village_service or VillageService()
        self._load_routing = routing_loader or load_routing_bundle

    @staticmethod
    def _validate_avoid_segments(segment_ids: list[str], bundle: VillageRoutingBundle) -> None:
        for sid in segment_ids:
            if sid not in bundle.segment_codes:
                raise NotFoundError(
                    f"Segment {sid!r} does not exist in village {bundle.village['village_code']!r}."
                )

    @staticmethod
    def _resolve_endpoint_node(
        endpoint: RouteEndpointRef,
        *,
        bundle: VillageRoutingBundle,
        label: str,
        engine: Any | None = None,
    ) -> tuple[str, dict[str, Any] | None]:
        """Resolve an endpoint ref to a valid village node_code and optional snap metadata."""
        if endpoint.node_id is not None:
            if endpoint.node_id not in bundle.node_by_code:
                raise NotFoundError(
                    f"{label} node {endpoint.node_id!r} was not found in village "
                    f"{bundle.village['village_code']!r}."
                )
            return endpoint.node_id, None

        assert endpoint.coordinates is not None
        if engine is not None:
            snap = engine.snap_location(endpoint.coordinates)
            return str(snap["nearest_node_id"]), dict(snap)

        best = min(
            bundle.nodes,
            key=lambda n: _geodesic_sq_dist(n["coordinates"], endpoint.coordinates or [0.0, 0.0]),
        )
        return str(best["node_code"]), None

    @staticmethod
    def _enforce_residential_privacy(
        *,
        bundle: VillageRoutingBundle,
        involved_node_codes: list[str],
        caller: AuthenticatedUser | None,
        had_auth_header: bool,
    ) -> bool:
        """Enforce conditional auth when non-synthetic residential access nodes are targeted."""
        is_res = any(nc in bundle.residential_node_codes for nc in involved_node_codes)
        is_synthetic = bool(bundle.village["is_synthetic"])
        if is_res and not is_synthetic:
            if caller is None:
                if had_auth_header:
                    raise UnauthenticatedError("Invalid authentication credentials.")
                raise UnauthenticatedError(
                    "Restricted residential routing requires an authenticated emergency_responder or administrator."
                )
            if caller.status != ProfileStatus.ACTIVE:
                raise ForbiddenError("This account is not active.")
            if caller.role not in _PRIVILEGED_ROLES:
                raise ForbiddenError(
                    "Public and citizen callers cannot access non-synthetic residential routes or nodes."
                )
        return is_res

    @staticmethod
    def _redact_nodes_for_caller(
        *,
        bundle: VillageRoutingBundle,
        caller: AuthenticatedUser | None,
    ) -> frozenset[str]:
        if bundle.village["is_synthetic"]:
            return frozenset()
        if (
            caller is not None
            and caller.status == ProfileStatus.ACTIVE
            and caller.role in _PRIVILEGED_ROLES
        ):
            return frozenset()
        return bundle.residential_node_codes

    async def _run_sync_bounded(self, fn: Any, *args: Any, **kwargs: Any) -> Any:
        try:
            return await asyncio.wait_for(
                anyio.to_thread.run_sync(lambda: fn(*args, **kwargs)),
                timeout=15.0,
            )
        except TimeoutError:
            raise ServiceUnavailableError(
                "GIS routing computation exceeded execution timeout.",
                code=ErrorCode.ROUTING_SERVICE_UNAVAILABLE,
            ) from None

    async def calculate_route(
        self,
        *,
        session_factory: async_sessionmaker[AsyncSession],
        payload: RouteCalculateRequest,
        caller: AuthenticatedUser | None,
        had_auth_header: bool,
    ) -> tuple[RouteCalculateResult, bool]:
        """Compute vehicle-aware routes & alternatives using live DB graph and Member 4 engine."""
        async with session_scope(session_factory) as db_session:
            bundle = await self._repo.load_village_routing_bundle(
                db_session, village_code=payload.village_id
            )

        self._validate_avoid_segments(payload.avoid_segment_ids, bundle)
        routing_mod = self._load_routing()

        network_payload = build_member4_network_payload(
            village=bundle.village,
            nodes=bundle.nodes,
            segments=bundle.segments,
            facilities=bundle.facilities,
            residential_access=bundle.residential_access,
            observations=bundle.observations,
        )
        assessments = build_member4_suitability_dicts(bundle.suitability_records)

        road_graph = await self._run_sync_bounded(
            routing_mod.road_graph_builder_cls().build_from_geojson,
            network_payload,
        )
        engine = routing_mod.routing_engine_cls(road_graph)

        origin_code, origin_snap = self._resolve_endpoint_node(
            payload.origin, bundle=bundle, label="Origin", engine=engine
        )
        dest_code, dest_snap = self._resolve_endpoint_node(
            payload.destination, bundle=bundle, label="Destination", engine=engine
        )

        contains_residential = self._enforce_residential_privacy(
            bundle=bundle,
            involved_node_codes=[origin_code, dest_code],
            caller=caller,
            had_auth_header=had_auth_header,
        )
        redact_nodes = self._redact_nodes_for_caller(bundle=bundle, caller=caller)

        policy = "vehicle_aware" if payload.prefer_verified_roads else "shortest_distance"

        def _compute() -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, Any] | None]:
            if payload.max_alternatives > 0:
                alt_bundle = routing_mod.calculate_alternative_routes_fn(
                    road_graph,
                    origin_code,
                    dest_code,
                    vehicle=payload.vehicle.value,
                    assessments=assessments,
                    excluded_segment_ids=payload.avoid_segment_ids,
                    max_alternatives=payload.max_alternatives,
                    policy=policy,
                    reference_time=payload.requested_at,
                )
                primary = alt_bundle["primary_route"]
                alts = alt_bundle["alternatives"]
            else:
                primary = engine.vehicle_route(
                    origin_code,
                    dest_code,
                    vehicle=payload.vehicle.value,
                    policy=policy,
                    assessments=assessments,
                    excluded_segment_ids=payload.avoid_segment_ids,
                    reference_time=payload.requested_at,
                )
                alts = []

            ho: dict[str, Any] | None = None
            if primary.get("status") == "no_supported_route":
                ho = routing_mod.find_handover_point_fn(
                    road_graph,
                    origin_code,
                    dest_code,
                    vehicle=payload.vehicle.value,
                    assessments=assessments,
                    excluded_segment_ids=payload.avoid_segment_ids,
                    policy=policy,
                    reference_time=payload.requested_at,
                )
            return primary, alts, ho

        primary_raw, alts_raw, handover_raw = await self._run_sync_bounded(_compute)
        is_sim = payload.scenario_id is not None
        prov = (
            DataProvenance.SIMULATED
            if is_sim
            else DataProvenance(bundle.village["provenance"])
        )
        result = normalize_route_outcome(
            village_code=payload.village_id,
            vehicle=payload.vehicle,
            scenario_id=payload.scenario_id,
            is_simulated=is_sim,
            provenance=prov,
            primary_raw=primary_raw,
            alternatives_raw=alts_raw,
            handover_raw=handover_raw,
            origin_snap_raw=origin_snap,
            dest_snap_raw=dest_snap,
            redact_node_ids=redact_nodes,
        )

        # Persist RouteHistory cleanly (nullable distances for non-route outcomes)
        async with session_scope(session_factory) as db_session:
            await self._repo.save_route_history(
                db_session,
                requester_id=caller.user_id if caller is not None else None,
                village_id=bundle.village["id"],
                vehicle_category=payload.vehicle.value,
                origin_node_id=bundle.node_uuid_by_code.get(origin_code),
                destination_node_id=bundle.node_uuid_by_code.get(dest_code),
                outcome=result.status.value,
                total_distance_m=(
                    result.recommended_route.total_distance_m
                    if result.recommended_route is not None
                    else None
                ),
                estimated_duration_s=(
                    result.recommended_route.estimated_duration_s
                    if result.recommended_route is not None
                    else None
                ),
                recommended_route_snapshot=(
                    result.recommended_route.model_dump(mode="json")
                    if result.recommended_route is not None
                    else None
                ),
                alternatives_snapshot=[a.model_dump(mode="json") for a in result.alternatives],
                handover_snapshot=(
                    result.handover.model_dump(mode="json")
                    if result.handover is not None
                    else None
                ),
                algorithm_metadata={"policy": policy, "scenario_id": payload.scenario_id},
                contains_residential_access=contains_residential,
            )

        return result, contains_residential and not bool(bundle.village["is_synthetic"])

    async def calculate_handover(
        self,
        *,
        session_factory: async_sessionmaker[AsyncSession],
        payload: HandoverRequest,
        caller: AuthenticatedUser | None,
        had_auth_header: bool,
    ) -> tuple[HandoverPointResult, bool]:
        """Compute verified handover candidate via Member 4 engine."""
        async with session_scope(session_factory) as db_session:
            bundle = await self._repo.load_village_routing_bundle(
                db_session, village_code=payload.village_id
            )

        self._validate_avoid_segments(payload.avoid_segment_ids, bundle)
        routing_mod = self._load_routing()

        network_payload = build_member4_network_payload(
            village=bundle.village,
            nodes=bundle.nodes,
            segments=bundle.segments,
            facilities=bundle.facilities,
            residential_access=bundle.residential_access,
            observations=bundle.observations,
        )
        assessments = build_member4_suitability_dicts(bundle.suitability_records)
        road_graph = await self._run_sync_bounded(
            routing_mod.road_graph_builder_cls().build_from_geojson,
            network_payload,
        )
        engine = routing_mod.routing_engine_cls(road_graph)

        origin_code, _ = self._resolve_endpoint_node(
            payload.origin, bundle=bundle, label="Origin", engine=engine
        )
        dest_code, _ = self._resolve_endpoint_node(
            payload.destination, bundle=bundle, label="Destination", engine=engine
        )
        contains_residential = self._enforce_residential_privacy(
            bundle=bundle,
            involved_node_codes=[origin_code, dest_code],
            caller=caller,
            had_auth_header=had_auth_header,
        )
        redact_nodes = self._redact_nodes_for_caller(bundle=bundle, caller=caller)

        ho_raw = await self._run_sync_bounded(
            routing_mod.find_handover_point_fn,
            road_graph,
            origin_code,
            dest_code,
            vehicle=payload.primary_vehicle.value,
            assessments=assessments,
            excluded_segment_ids=payload.avoid_segment_ids,
        )
        is_sim = payload.scenario_id is not None
        prov = (
            DataProvenance.SIMULATED
            if is_sim
            else DataProvenance(bundle.village["provenance"])
        )
        result = normalize_handover_output(
            ho_raw,
            village_code=payload.village_id,
            primary_vehicle=payload.primary_vehicle,
            is_simulated=is_sim,
            provenance=prov,
            redact_node_ids=redact_nodes,
        )

        async with session_scope(session_factory) as db_session:
            await self._repo.save_route_history(
                db_session,
                requester_id=caller.user_id if caller is not None else None,
                village_id=bundle.village["id"],
                vehicle_category=payload.primary_vehicle.value,
                origin_node_id=bundle.node_uuid_by_code.get(origin_code),
                destination_node_id=bundle.node_uuid_by_code.get(dest_code),
                outcome=(
                    RoutingOutcome.HANDOVER_AVAILABLE.value
                    if result.found
                    else RoutingOutcome.NO_FEASIBLE_ROUTE.value
                ),
                total_distance_m=None,
                estimated_duration_s=None,
                recommended_route_snapshot=None,
                alternatives_snapshot=[],
                handover_snapshot=result.model_dump(mode="json"),
                algorithm_metadata={"operation": "handover", "scenario_id": payload.scenario_id},
                contains_residential_access=contains_residential,
            )

        return result, contains_residential and not bool(bundle.village["is_synthetic"])

    async def list_scenarios(
        self,
        *,
        session_factory: async_sessionmaker[AsyncSession],
        village_code: str,
    ) -> ScenarioListPayload:
        """List SC-001..SC-005 authoritative demo presets without inserting simulation history."""
        async with session_scope(session_factory) as db_session:
            await self._village_service.get_village_identity_or_404(db_session, village_code)

        defs = load_authoritative_scenarios(
            scenarios_dir=self._settings.resolved_gis_scenarios_dir,
            village_code=village_code,
        )
        return ScenarioListPayload(
            village_id=village_code,
            scenarios=[d.metadata for d in defs],
        )

    async def run_monsoon_simulation(
        self,
        *,
        session_factory: async_sessionmaker[AsyncSession],
        payload: SimulationRequest,
        caller: AuthenticatedUser | None,
        had_auth_header: bool,
    ) -> tuple[SimulationResult, bool]:
        """Run isolated non-destructive Monsoon Reachability Simulator and log simulation_history."""
        async with session_scope(session_factory) as db_session:
            bundle = await self._repo.load_village_routing_bundle(
                db_session, village_code=payload.village_id
            )

        self._validate_avoid_segments(payload.custom_closed_segment_ids, bundle)
        self._validate_avoid_segments([s.segment_id for s in payload.affected_segments], bundle)

        raw_intensity = payload.parameters.get(
            "synthetic_severity_index", payload.parameters.get("rainfall_intensity")
        )
        eff_intensity: float | None = None
        if raw_intensity is not None:
            if isinstance(raw_intensity, bool) or not isinstance(raw_intensity, (int, float)):
                raise BadRequestError("Simulation intensity parameter must be a numeric index between 0 and 100.")
            eff_intensity = float(raw_intensity)
            if not math.isfinite(eff_intensity) or not (0.0 <= eff_intensity <= 100.0):
                raise BadRequestError("Simulation intensity must lie between 0 and 100.")

        scenario_rec: ScenarioDefinitionRecord | None = None
        if payload.scenario_id is not None:
            all_defs = load_authoritative_scenarios(
                scenarios_dir=self._settings.resolved_gis_scenarios_dir,
                village_code=payload.village_id,
            )
            scenario_rec = next(
                (d for d in all_defs if d.metadata.scenario_id == payload.scenario_id), None
            )
            if scenario_rec is None:
                raise NotFoundError(
                    f"Scenario {payload.scenario_id!r} was not found for village {payload.village_id!r}."
                )

        if scenario_rec is not None:
            internal_scenario = scenario_rec.internal_scenario_name
            db_scenario_type = scenario_rec.db_scenario_type
            public_type = scenario_rec.metadata.scenario_type
            scenario_name = scenario_rec.metadata.name
            is_preset = True
        else:
            assert payload.scenario_type is not None
            internal_scenario, db_scenario_type = _PUBLIC_TYPE_TO_DEFAULT_DB[payload.scenario_type]
            public_type = payload.scenario_type
            scenario_name = payload.scenario_type.replace("_", " ").title()
            is_preset = False

        routing_mod = self._load_routing()
        network_payload = build_member4_network_payload(
            village=bundle.village,
            nodes=bundle.nodes,
            segments=bundle.segments,
            facilities=bundle.facilities,
            residential_access=bundle.residential_access,
            observations=bundle.observations,
        )
        assessments = build_member4_suitability_dicts(bundle.suitability_records)
        road_graph = await self._run_sync_bounded(
            routing_mod.road_graph_builder_cls().build_from_geojson,
            network_payload,
        )
        engine = routing_mod.routing_engine_cls(road_graph)

        default_origin = str(bundle.nodes[0]["node_code"])
        default_dest = (
            str(bundle.facilities[0]["access_node_code"])
            if bundle.facilities
            else str(bundle.nodes[-1]["node_code"])
        )
        if payload.origin is not None:
            origin_code, _ = self._resolve_endpoint_node(
                payload.origin, bundle=bundle, label="Origin", engine=engine
            )
        else:
            origin_code = default_origin
        if payload.destination is not None:
            dest_code, _ = self._resolve_endpoint_node(
                payload.destination, bundle=bundle, label="Destination", engine=engine
            )
        else:
            dest_code = default_dest

        contains_residential = self._enforce_residential_privacy(
            bundle=bundle,
            involved_node_codes=[origin_code, dest_code],
            caller=caller,
            had_auth_header=had_auth_header,
        )
        redact_nodes = self._redact_nodes_for_caller(bundle=bundle, caller=caller)

        custom_overrides = [
            {
                "segment_id": s.segment_id,
                "condition": s.condition.value,
                "closed": s.closed,
                "severity": s.severity.value,
                "reason": s.reason,
            }
            for s in payload.affected_segments
        ]

        def _simulate() -> dict[str, Any]:
            simulator = routing_mod.monsoon_simulator_cls.from_network_data(
                road_graph,
                facilities_fc=network_payload["facilities"],
                residential_fc=network_payload["residential_access"],
            )
            return simulator.simulate(
                origin_node_id=origin_code,
                destination_node_id=dest_code,
                vehicle=payload.vehicle.value,
                scenario=internal_scenario,
                rainfall_intensity=eff_intensity,
                assessments=assessments,
                excluded_segment_ids=payload.custom_closed_segment_ids,
                custom_overrides=custom_overrides,
                village_id=payload.village_id,
            )

        raw_sim = await self._run_sync_bounded(_simulate)
        result = normalize_simulation_output(
            raw_sim,
            village_code=payload.village_id,
            scenario_id=payload.scenario_id or (scenario_rec.metadata.scenario_id if scenario_rec else None),
            public_scenario_type=public_type,
            scenario_name=scenario_name,
            vehicle=payload.vehicle,
            redact_node_ids=redact_nodes,
        )

        async with session_scope(session_factory) as db_session:
            await self._repo.save_simulation_history(
                db_session,
                requester_id=caller.user_id if caller is not None else None,
                village_id=bundle.village["id"],
                scenario_code=result.scenario_id,
                scenario_type=db_scenario_type.value,
                is_preset=is_preset,
                vehicle_category=payload.vehicle.value,
                origin_node_id=bundle.node_uuid_by_code.get(origin_code),
                destination_node_id=bundle.node_uuid_by_code.get(dest_code),
                parameters={
                    **{k: v for k, v in payload.parameters.items() if k != "rainfall_mm_hr"},
                    **({"synthetic_severity_index": eff_intensity} if eff_intensity is not None else {}),
                },
                affected_segments_snapshot=[s.model_dump(mode="json") for s in result.affected_segments],
                baseline_result_snapshot=(
                    result.baseline_route.model_dump(mode="json")
                    if result.baseline_route is not None
                    else None
                ),
                simulated_result_snapshot={
                    "simulation_id": result.simulation_id,
                    "scenario_type": result.scenario_type,
                    "simulated_route": (
                        result.simulated_route.model_dump(mode="json")
                        if result.simulated_route is not None
                        else None
                    ),
                },
                disconnected_destinations_snapshot={
                    "disconnected_node_ids": result.disconnected_node_ids,
                    "unreachable_facility_ids": result.unreachable_facility_ids,
                },
                comparison_metrics=(
                    result.route_comparison.model_dump(mode="json")
                    if result.route_comparison is not None
                    else None
                ),
            )

        return result, contains_residential and not bool(bundle.village["is_synthetic"])
