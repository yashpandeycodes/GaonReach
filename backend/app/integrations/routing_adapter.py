"""Typed in-process adapter, suitability translator, scenario loader, and lazy factory for Member 4 GIS routing.

Isolates all imports of ``app.routing`` (owned by Member 4 on ``origin/feature/gis-routing`` /
``origin/main``) so FastAPI startup succeeds cleanly while ``backend/app/routing/`` is absent
on ``feature/backend``. Raises truthful 503 ``ROUTING_SERVICE_UNAVAILABLE`` if unavailable.
"""

from __future__ import annotations

import importlib
import json
import logging
import math
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.core.exceptions import BadRequestError, ErrorCode, NotFoundError, ServiceUnavailableError
from app.core.logging import LOGGER_NAME
from app.models.enums import (
    DataProvenance,
    FacilityCategory,
    RoadCondition,
    RoutingOutcome,
    SeverityLevel,
    SimulationScenarioType,
    VehicleCategory,
)
from app.schemas.analytics import (
    BottleneckAnalysisResult,
    BottleneckSummary,
    BridgeImpact,
    FacilityAccessibilitySummary,
)
from app.schemas.common import format_utc_timestamp, utc_now
from app.schemas.routing import (
    HandoverPointResult,
    NearestSegmentSnap,
    RouteCalculateResult,
    RouteOption,
)
from app.schemas.simulations import (
    PublicScenarioType,
    RouteComparison,
    ScenarioMetadata,
    SimulationAffectedSegment,
    SimulationResult,
)
from app.schemas.villages import GeoJSONLineString, GeoJSONPoint

logger = logging.getLogger(LOGGER_NAME)

# Exact five authoritative scenarios (excludes simulation_config.json / infrastructure_config.json)
AUTHORITATIVE_SCENARIO_SPECS: tuple[tuple[str, str, PublicScenarioType, SimulationScenarioType], ...] = (
    ("SC-001", "normal.json", "normal", SimulationScenarioType.NORMAL),
    ("SC-002", "heavy_rain.json", "heavy_rain", SimulationScenarioType.HEAVY_RAIN),
    (
        "SC-003",
        "localized_waterlogging.json",
        "waterlogging",
        SimulationScenarioType.LOCALIZED_WATERLOGGING,
    ),
    ("SC-004", "bridge_closure.json", "custom_closure", SimulationScenarioType.BRIDGE_CLOSURE),
    (
        "SC-005",
        "restricted_final_lane.json",
        "custom_closure",
        SimulationScenarioType.RESTRICTED_FINAL_LANE,
    ),
)

_BACKEND_TO_MEMBER4_SUITABILITY: dict[str, str] = {
    "passable": "suitable",
    "caution": "caution",
    "impassable": "unsuitable",
    "unknown": "unknown",
}

_REASON_CODE_MAP: dict[str, str] = {
    "disconnected_network": "disconnected_network",
    "confirmed_closures": "confirmed_closures",
    "scenario_disconnection": "confirmed_closures",
    "insufficient_evidence": "insufficient_evidence",
    "vehicle_unsuitable": "vehicle_unsuitable",
    "snap_failed": "snap_failed",
}

_ROUTING_DISCLAIMER = (
    "Decision-support routing estimate only; does not replace official road closures or emergency dispatch judgement."
)
_HANDOVER_DISCLAIMER = (
    "Decision-support handover estimate only; verify road clearance and transfer safety on-site."
)
_SIMULATION_DISCLAIMER = (
    "Simulation output only; synthetic scenario model without modifying live road network records."
)


@dataclass(frozen=True, slots=True)
class LoadedRoutingBundle:
    """Isolated runtime handles for Member 4 ``app.routing`` components."""

    road_graph_builder_cls: Any
    routing_engine_cls: Any
    monsoon_simulator_cls: Any
    find_handover_point_fn: Any
    calculate_alternative_routes_fn: Any


@dataclass(frozen=True, slots=True)
class ScenarioDefinitionRecord:
    """Authoritative scenario descriptor uniting public API metadata & internal simulator ID."""

    metadata: ScenarioMetadata
    internal_scenario_name: str
    db_scenario_type: SimulationScenarioType


def load_routing_bundle() -> LoadedRoutingBundle:
    """Lazily import Member 4 ``app.routing`` modules or raise truthful 503 ``ROUTING_SERVICE_UNAVAILABLE``."""
    try:
        gb_mod = importlib.import_module("app.routing.graph_builder")
        re_mod = importlib.import_module("app.routing.routing_engine")
        ho_mod = importlib.import_module("app.routing.handover")
        alt_mod = importlib.import_module("app.routing.alternatives")
        sim_mod = importlib.import_module("app.routing.simulation.engine")
        return LoadedRoutingBundle(
            road_graph_builder_cls=gb_mod.RoadGraphBuilder,
            routing_engine_cls=re_mod.RoutingEngine,
            monsoon_simulator_cls=sim_mod.MonsoonSimulator,
            find_handover_point_fn=ho_mod.find_handover_point,
            calculate_alternative_routes_fn=alt_mod.calculate_alternative_routes,
        )
    except Exception as exc:
        logger.info(
            "Member 4 routing package is unavailable in runtime environment",
            extra={"event": "routing_module_unavailable", "error_type": type(exc).__name__},
        )
        raise ServiceUnavailableError(
            "GIS routing engine (backend/app/routing from origin/feature/gis-routing or origin/main) "
            "is not available in this backend runtime.",
            code=ErrorCode.ROUTING_SERVICE_UNAVAILABLE,
        ) from None


def translate_suitability_value(backend_suitability: str) -> str:
    """Translate canonical backend suitability (passable/caution/impassable/unknown)
    to Member 4 suitability_adapter status (suitable/caution/unsuitable/unknown).
    """
    return _BACKEND_TO_MEMBER4_SUITABILITY.get(backend_suitability.strip().lower(), "unknown")


def build_member4_suitability_dicts(
    records: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Convert canonical backend assessments (key ``suitability``) into Member 4 dictionaries
    (key ``passability`` with values suitable|caution|unsuitable|unknown) in one place.
    """
    adapted: list[dict[str, Any]] = []
    for item in records:
        mapped_status = translate_suitability_value(str(item.get("suitability", "unknown")))
        adapted.append(
            {
                "segment_id": str(item["segment_id"]),
                "vehicle": str(item["vehicle"]),
                "passability": mapped_status,
                "condition": str(item.get("condition", RoadCondition.UNKNOWN.value)),
                "confidence": item.get("confidence"),
                "reasons": list(item.get("supporting_reasons") or []),
                "verification_status": str(item.get("verification_status", "unverified")),
                "freshness_status": str(item.get("freshness_status", "unknown")),
                "observed_at": item.get("evidence_timestamp"),
                "source": str(item.get("provenance", "ai_inferred")),
            }
        )
    return adapted


def _sanitize_scenario_parameters(raw_params: Mapping[str, Any]) -> dict[str, Any]:
    """Strip misleading 'rainfall_mm_hr' label and express numeric intensity cleanly as synthetic severity."""
    cleaned: dict[str, Any] = {}
    for k, v in raw_params.items():
        if k == "rainfall_mm_hr":
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                cleaned["synthetic_severity_index"] = max(0.0, min(100.0, float(v)))
        else:
            cleaned[str(k)] = v
    return cleaned


def load_authoritative_scenarios(
    *,
    scenarios_dir: Path,
    village_code: str,
) -> list[ScenarioDefinitionRecord]:
    """Load the strict five authoritative scenario JSON files for ``village_code``."""
    if not scenarios_dir.is_dir():
        raise ServiceUnavailableError(
            "Authoritative GIS scenario definitions directory is not present in this runtime workspace.",
            code=ErrorCode.ROUTING_SERVICE_UNAVAILABLE,
        )

    records: list[ScenarioDefinitionRecord] = []
    for expected_id, filename, public_type, db_type in AUTHORITATIVE_SCENARIO_SPECS:
        file_path = scenarios_dir / filename
        if not file_path.is_file():
            raise ServiceUnavailableError(
                f"Required scenario definition file '{filename}' was not found.",
                code=ErrorCode.ROUTING_SERVICE_UNAVAILABLE,
            )
        raw = json.loads(file_path.read_text(encoding="utf-8"))
        file_village = str(raw.get("village_id", ""))
        if file_village and file_village != village_code:
            continue

        affected_list = [
            SimulationAffectedSegment(
                segment_id=str(seg["segment_id"]),
                condition=RoadCondition(str(seg.get("condition", "unknown"))),
                closed=bool(seg.get("closed", False)),
                severity=SeverityLevel(str(seg.get("severity", "unknown"))),
                reason=str(seg.get("reason", "Simulated scenario condition.")),
            )
            for seg in (raw.get("affected_segments") or [])
        ]
        meta = ScenarioMetadata(
            scenario_id=str(raw.get("scenario_id") or expected_id),
            village_id=village_code,
            name=str(raw.get("name") or expected_id),
            scenario_type=public_type,
            is_simulation=True,
            provenance="simulated",
            reference_timestamp=str(raw.get("reference_timestamp") or format_utc_timestamp(utc_now())),
            description=str(raw.get("description") or ""),
            explanation=str(raw.get("explanation") or ""),
            parameters=_sanitize_scenario_parameters(raw.get("parameters") or {}),
            affected_segments=affected_list,
        )
        records.append(
            ScenarioDefinitionRecord(
                metadata=meta,
                internal_scenario_name=filename[:-5],
                db_scenario_type=db_type,
            )
        )
    return records


def build_member4_network_payload(
    *,
    village: Mapping[str, Any],
    nodes: Sequence[Mapping[str, Any]],
    segments: Sequence[Mapping[str, Any]],
    facilities: Sequence[Mapping[str, Any]],
    residential_access: Sequence[Mapping[str, Any]],
    observations: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    """Assemble in-memory Phase 1 GeoJSON structure expected by Member 4 ``RoadGraphBuilder.build_from_geojson``."""
    return {
        "village": {
            "village_id": str(village["village_code"]),
            "name": str(village["name"]),
            "provenance": str(village["provenance"]),
            "is_synthetic": bool(village["is_synthetic"]),
        },
        "nodes": {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "geometry": {"type": "Point", "coordinates": list(n["coordinates"])},
                    "properties": {
                        "id": str(n["node_code"]),
                        "name": str(n["name"]),
                        "node_type": str(n["node_type"]),
                        "village_id": str(village["village_code"]),
                        "is_entry_point": bool(n["is_entry_point"]),
                        "is_handover_candidate": bool(n["is_handover_candidate"]),
                        "source": str(n.get("source_name") or n["provenance"]),
                        "verification_status": str(n["verification_status"]),
                    },
                }
                for n in nodes
            ],
        },
        "roads": {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "geometry": {"type": "LineString", "coordinates": [list(p) for p in s["coordinates"]]},
                    "properties": {
                        "id": str(s["segment_code"]),
                        "name": str(s["name"]),
                        "start_node_id": str(s["start_node_code"]),
                        "end_node_id": str(s["end_node_code"]),
                        "length_m": float(s["length_m"]),
                        "width_m": float(s["width_m"]) if s["width_m"] is not None else None,
                        "surface": s["surface"],
                        "road_type": str(s["road_type"]),
                        "condition": str(s["effective_condition"]),
                        "is_bidirectional": bool(s["is_bidirectional"]),
                        "is_bridge": bool(s["is_bridge"]),
                        "is_closed_confirmed": bool(s["is_closed_confirmed"]),
                        "waterlogging_prone": bool(s["waterlogging_prone"]),
                        "drainage_quality": s["drainage_quality"],
                        "source": str(s.get("source_name") or s["provenance"]),
                        "verification_status": str(s["verification_status"]),
                        "confidence": s.get("effective_confidence"),
                        "observed_at": (
                            s["effective_observed_at"].isoformat()
                            if isinstance(s.get("effective_observed_at"), datetime)
                            else None
                        ),
                    },
                }
                for s in segments
            ],
        },
        "facilities": {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "geometry": {"type": "Point", "coordinates": list(f["coordinates"])},
                    "properties": {
                        "id": str(f["facility_code"]),
                        "name": str(f["name"]),
                        "category": str(f["category"]),
                        "access_node_id": str(f["access_node_code"]),
                    },
                }
                for f in facilities
            ],
        },
        "residential_access": {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "geometry": {"type": "Point", "coordinates": list(r["coordinates"])},
                    "properties": {
                        "id": str(r["access_code"]),
                        "node_id": str(r["node_code"]),
                        "access_node_id": str(r["node_code"]),
                        "cluster_name": str(r["cluster_name"]),
                        "is_synthetic": bool(r["is_synthetic"]),
                    },
                }
                for r in residential_access
            ],
        },
        "observations": {
            "observations": [
                {
                    "id": str(o["observation_code"] or ""),
                    "segment_id": str(o["segment_code"]),
                    "condition": str(o["condition"]),
                    "severity": str(o["severity"]),
                    "confidence": o["confidence"],
                    "verification_status": str(o["verification_status"]),
                    "provenance": str(o["provenance"]),
                    "observed_at": (
                        o["observed_at"].isoformat() if isinstance(o["observed_at"], datetime) else None
                    ),
                }
                for o in observations
            ]
        },
    }


def _to_route_option(
    raw_route: Mapping[str, Any] | None,
    *,
    rank: int,
    role: str,
    label_prefix: str = "",
) -> RouteOption | None:
    if not raw_route or raw_route.get("status") != "route_found":
        return None
    geom = raw_route.get("geometry")
    seg_ids = [str(s) for s in (raw_route.get("segment_ids") or [])]
    node_ids = [str(n) for n in (raw_route.get("node_ids") or [])]
    if not geom or len(seg_ids) < 1 or len(node_ids) < 2:
        return None

    metrics = raw_route.get("metrics") or {}
    cond_raw = metrics.get("condition_distribution") or metrics.get("road_type_distribution") or {}
    cond_summary = {
        str(k): int(v) for k, v in cond_raw.items() if isinstance(v, (int, float)) and v >= 0
    }
    sim_ratio = raw_route.get("similarity_ratio")
    if sim_ratio is None and raw_route.get("overlap_ratio") is not None:
        sim_ratio = float(raw_route["overlap_ratio"])

    return RouteOption(
        route_id=str(raw_route.get("route_id") or f"{role}-{rank}-{uuid.uuid4().hex[:6]}"),
        rank=rank,
        label=str(raw_route.get("label") or f"{label_prefix}{str(raw_route.get('vehicle', 'route')).replace('_', ' ').title()} Route ({rank})"),
        role=role,  # type: ignore[arg-type]
        segment_ids=seg_ids,
        node_ids=node_ids,
        geometry=GeoJSONLineString(coordinates=[list(pt) for pt in geom["coordinates"]]),
        total_distance_m=float(raw_route["total_distance_m"]),
        estimated_duration_s=(
            float(raw_route["estimated_duration_s"])
            if raw_route.get("estimated_duration_s") is not None
            else None
        ),
        cost_score=float(raw_route.get("routing_cost") or raw_route["total_distance_m"]),
        condition_summary=cond_summary,
        evidence_references=[str(e) for e in (raw_route.get("evidence_references") or [])],
        restrictions=[
            str(r.get("reason") or r.get("segment_id") or r)
            for r in (raw_route.get("excluded_segments") or [])
        ],
        warnings=[str(w) for w in (raw_route.get("evidence_limitations") or []) if str(w).strip()],
        uncertainty_flags=[str(u) for u in (raw_route.get("uncertainty_flags") or []) if str(u).strip()],
        similarity_ratio=(max(0.0, min(1.0, float(sim_ratio))) if sim_ratio is not None else None),
        explanation=str(raw_route.get("explanation") or "Vehicle-aware graph path calculation."),
    )


def _to_snap_model(raw_snap: Mapping[str, Any] | None) -> NearestSegmentSnap | None:
    if not raw_snap:
        return None
    coords = raw_snap.get("snapped_coordinates")
    seg_id = raw_snap.get("nearest_segment_id")
    if not coords or not seg_id:
        return None
    return NearestSegmentSnap(
        segment_id=str(seg_id),
        snapped_point=GeoJSONPoint(coordinates=list(coords)),
        distance_m=float(raw_snap.get("snap_distance_m", 0.0)),
        fraction_along_segment=max(0.0, min(1.0, float(raw_snap.get("fraction_along_segment", 0.0)))),
    )


def normalize_handover_output(
    raw_ho: Mapping[str, Any],
    *,
    village_code: str,
    primary_vehicle: VehicleCategory,
    is_simulated: bool,
    provenance: DataProvenance,
    redact_node_ids: frozenset[str] = frozenset(),
    computed_at: datetime | None = None,
) -> HandoverPointResult:
    """Convert Member 4 handover dictionary into canonical ``HandoverPointResult``."""
    ts = format_utc_timestamp(computed_at or utc_now())
    cand = raw_ho.get("handover_candidate")
    ho_status = str(raw_ho.get("status", ""))
    found = bool(cand) and ho_status == "handover_candidate_available"

    node_id: str | None = None
    segment_id: str | None = None
    location: GeoJSONPoint | None = None
    remaining_distance_m: float | None = None

    if found and isinstance(cand, Mapping):
        cand_node = str(cand.get("node_id") or "")
        if cand_node and cand_node not in redact_node_ids:
            node_id = cand_node
            cand_coords = cand.get("coordinates")
            if isinstance(cand_coords, (list, tuple)) and len(cand_coords) == 2:
                location = GeoJSONPoint(coordinates=[float(cand_coords[0]), float(cand_coords[1])])
            veh_route = cand.get("vehicle_route") or {}
            seg_ids = veh_route.get("segment_ids") or []
            if seg_ids:
                segment_id = str(seg_ids[-1])
            rem = cand.get("remaining_network_distance_m")
            if rem is not None:
                remaining_distance_m = float(rem)
        else:
            found = False

    warnings: list[str] = []
    if not found and raw_ho.get("unverified_candidates_requiring_confirmation"):
        warnings.append(
            "Unverified handover candidates exist nearby; field confirmation required before dispatch."
        )
    if raw_ho.get("requires_human_confirmation", True):
        warnings.append("Remaining last-mile access requires human confirmation.")

    blocking: list[str] = []
    if isinstance(cand, Mapping):
        blocking = [str(s) for s in (cand.get("remaining_network_segment_ids") or [])]

    return HandoverPointResult(
        found=found,
        village_id=village_code,
        node_id=node_id,
        segment_id=segment_id,
        location=location,
        primary_vehicle=primary_vehicle,
        suggested_secondary_vehicle=(VehicleCategory.TWO_WHEELER if found else None),
        remaining_distance_m=remaining_distance_m,
        blocking_segment_ids=blocking,
        reason=str(raw_ho.get("explanation") or raw_ho.get("restriction_reason") or "Handover evaluation completed."),
        warnings=warnings,
        is_simulated=is_simulated,
        provenance=provenance,
        disclaimer=_HANDOVER_DISCLAIMER,
        computed_at=ts,
    )


def normalize_route_outcome(
    *,
    village_code: str,
    vehicle: VehicleCategory,
    scenario_id: str | None,
    is_simulated: bool,
    provenance: DataProvenance,
    primary_raw: Mapping[str, Any],
    alternatives_raw: Sequence[Mapping[str, Any]] = (),
    handover_raw: Mapping[str, Any] | None = None,
    origin_snap_raw: Mapping[str, Any] | None = None,
    dest_snap_raw: Mapping[str, Any] | None = None,
    redact_node_ids: frozenset[str] = frozenset(),
    computed_at: datetime | None = None,
) -> RouteCalculateResult:
    """Normalize Member 4 routing & handover results into canonical ``RouteCalculateResult``.

    Explicitly rejects fabricated routes when origin and destination collapse to ``same_location``.
    """
    ts = format_utc_timestamp(computed_at or utc_now())
    raw_status = str(primary_raw.get("status", ""))

    if raw_status == "same_location":
        raise BadRequestError(
            "Origin and destination resolve to the same network location; identical-endpoint routing "
            "is pending contract ratification for 'same_location' outcomes and cannot fabricate a route."
        )

    origin_snap = _to_snap_model(origin_snap_raw)
    dest_snap = _to_snap_model(dest_snap_raw)

    blocking_ids = [
        str(item["segment_id"])
        for item in (primary_raw.get("excluded_segments") or [])
        if isinstance(item, Mapping) and item.get("segment_id")
    ]
    warnings = [str(w) for w in (primary_raw.get("evidence_limitations") or []) if str(w).strip()]
    uncertainty = [str(u) for u in (primary_raw.get("uncertainty_flags") or []) if str(u).strip()]

    if raw_status == "route_found":
        rec = _to_route_option(primary_raw, rank=1, role="primary")
        if rec is None:
            raise ServiceUnavailableError(
                "Routing engine returned incomplete route geometry.",
                code=ErrorCode.ROUTING_SERVICE_UNAVAILABLE,
            )
        alts: list[RouteOption] = []
        for idx, alt in enumerate(alternatives_raw, start=2):
            opt = _to_route_option(alt, rank=idx, role="alternative")
            if opt is not None:
                alts.append(opt)
        return RouteCalculateResult(
            status=RoutingOutcome.ROUTE_FOUND,
            village_id=village_code,
            vehicle=vehicle,
            scenario_id=scenario_id,
            is_simulated=is_simulated,
            provenance=provenance,
            origin_snap=origin_snap,
            destination_snap=dest_snap,
            recommended_route=rec,
            alternatives=alts,
            handover=None,
            blocking_segment_ids=blocking_ids,
            reason_code=None,
            warnings=warnings,
            uncertainty_flags=uncertainty,
            disclaimer=_ROUTING_DISCLAIMER,
            computed_at=ts,
        )

    ho_result: HandoverPointResult | None = None
    if handover_raw is not None:
        ho_result = normalize_handover_output(
            handover_raw,
            village_code=village_code,
            primary_vehicle=vehicle,
            is_simulated=is_simulated,
            provenance=provenance,
            redact_node_ids=redact_node_ids,
            computed_at=computed_at,
        )

    if ho_result is not None and ho_result.found:
        return RouteCalculateResult(
            status=RoutingOutcome.HANDOVER_AVAILABLE,
            village_id=village_code,
            vehicle=vehicle,
            scenario_id=scenario_id,
            is_simulated=is_simulated,
            provenance=provenance,
            origin_snap=origin_snap,
            destination_snap=dest_snap,
            recommended_route=None,
            alternatives=[],
            handover=ho_result,
            blocking_segment_ids=blocking_ids or ho_result.blocking_segment_ids,
            reason_code="vehicle_unsuitable",
            warnings=warnings or ho_result.warnings,
            uncertainty_flags=uncertainty,
            disclaimer=_ROUTING_DISCLAIMER,
            computed_at=ts,
        )

    raw_reason = str(primary_raw.get("no_route_reason") or "vehicle_unsuitable")
    canonical_reason = _REASON_CODE_MAP.get(raw_reason, "vehicle_unsuitable")
    outcome = (
        RoutingOutcome.INSUFFICIENT_EVIDENCE
        if canonical_reason == "insufficient_evidence"
        else RoutingOutcome.NO_FEASIBLE_ROUTE
    )
    return RouteCalculateResult(
        status=outcome,
        village_id=village_code,
        vehicle=vehicle,
        scenario_id=scenario_id,
        is_simulated=is_simulated,
        provenance=provenance,
        origin_snap=origin_snap,
        destination_snap=dest_snap,
        recommended_route=None,
        alternatives=[],
        handover=ho_result,
        blocking_segment_ids=blocking_ids,
        reason_code=canonical_reason,  # type: ignore[arg-type]
        warnings=warnings or [str(primary_raw.get("explanation") or "No feasible route available.")],
        uncertainty_flags=uncertainty,
        disclaimer=_ROUTING_DISCLAIMER,
        computed_at=ts,
    )


def _map_temp_state_to_contract(raw_state: str, raw_cond: str) -> tuple[RoadCondition, SeverityLevel]:
    try:
        cond = RoadCondition(raw_cond)
    except ValueError:
        cond = {
            "waterlogging": RoadCondition.WATERLOGGING,
            "degraded": RoadCondition.DAMAGED,
            "closed": RoadCondition.OBSTRUCTION,
            "restricted": RoadCondition.OBSTRUCTION,
            "caution": RoadCondition.POTHOLES,
            "unaffected": RoadCondition.NORMAL,
        }.get(raw_state, RoadCondition.UNKNOWN)

    sev_by_state = {
        "closed": SeverityLevel.HIGH,
        "restricted": SeverityLevel.HIGH,
        "waterlogging": SeverityLevel.HIGH,
        "degraded": SeverityLevel.MODERATE,
        "caution": SeverityLevel.LOW,
        "unaffected": SeverityLevel.NONE,
        "insufficient_information": SeverityLevel.UNKNOWN,
    }
    return cond, sev_by_state.get(raw_state, SeverityLevel.UNKNOWN)


def normalize_simulation_output(
    raw_sim: Mapping[str, Any],
    *,
    village_code: str,
    scenario_id: str | None,
    public_scenario_type: PublicScenarioType,
    scenario_name: str,
    vehicle: VehicleCategory,
    redact_node_ids: frozenset[str] = frozenset(),
    computed_at: datetime | None = None,
) -> SimulationResult:
    """Normalize Member 4 ``MonsoonSimulator.simulate()`` output into ``SimulationResult``."""
    ts = format_utc_timestamp(computed_at or utc_now())
    impact = raw_sim.get("impact") or {}
    seg_states = raw_sim.get("segment_states") or {}
    affected_segments: list[SimulationAffectedSegment] = []

    for seg_id, state_info in sorted(seg_states.items()):
        if not isinstance(state_info, Mapping):
            continue
        state_val = str(state_info.get("temporary_state") or state_info.get("state") or "unaffected")
        if state_val == "unaffected" and not state_info.get("closed"):
            continue
        cond, sev = _map_temp_state_to_contract(state_val, str(state_info.get("condition", "unknown")))
        affected_segments.append(
            SimulationAffectedSegment(
                segment_id=str(seg_id),
                condition=cond,
                closed=bool(state_info.get("closed", state_val == "closed")),
                severity=sev,
                reason=str(state_info.get("reason") or f"Simulated temporary state: {state_val}."),
            )
        )

    affected_ids = [str(s) for s in (impact.get("affected_segment_ids") or [a.segment_id for a in affected_segments])]
    closed_ids = [str(s) for s in (impact.get("closed_segment_ids") or [a.segment_id for a in affected_segments if a.closed])]

    raw_isolated = [
        str(nid)
        for cluster in (impact.get("isolated_clusters") or [])
        for nid in (cluster.get("node_ids") or [])
    ]
    if not raw_isolated:
        raw_isolated = [str(n) for n in (impact.get("newly_isolated_node_ids") or [])]
    disconnected_nodes = sorted({n for n in raw_isolated if n not in redact_node_ids})

    unreachable_facilities = sorted(
        {str(f) for f in (impact.get("newly_inaccessible_facility_ids") or [])}
    )

    metrics = raw_sim.get("accessibility_metrics") or {}
    baseline_comp = int(metrics.get("baseline_component_count") or 1)
    sim_comp = int(metrics.get("simulated_component_count") or baseline_comp)

    base_route = _to_route_option((raw_sim.get("baseline") or {}).get("route"), rank=1, role="reference")
    sim_route = _to_route_option((raw_sim.get("simulated") or {}).get("route"), rank=1, role="primary")

    raw_comp = raw_sim.get("route_comparison") or {}
    route_comparison: RouteComparison | None = None
    if raw_comp:
        base_reach = bool(raw_comp.get("baseline_reachable", base_route is not None))
        sim_reach = bool(raw_comp.get("simulated_reachable", sim_route is not None))
        base_dist = raw_comp.get("baseline_distance_m")
        sim_dist = raw_comp.get("simulated_distance_m")
        delta = raw_comp.get("additional_distance_m")
        route_comparison = RouteComparison(
            baseline_reachable=base_reach,
            simulated_reachable=sim_reach,
            baseline_distance_m=(float(base_dist) if base_dist is not None else None),
            simulated_distance_m=(float(sim_dist) if sim_dist is not None else None),
            distance_delta_m=(float(delta) if delta is not None else None),
            detour_required=bool(raw_comp.get("rerouted", False)),
            summary=str(raw_comp.get("summary") or "Simulation baseline vs scenario route comparison."),
        )

    restrictions = [f"simulated_closure:{sid}" for sid in closed_ids]
    explanations = [str(e) for e in (raw_sim.get("explanations") or []) if str(e).strip()]

    return SimulationResult(
        simulation_id=str(raw_sim.get("simulation_id") or f"SIM-{uuid.uuid4().hex[:8]}"),
        village_id=village_code,
        scenario_id=scenario_id,
        scenario_type=public_scenario_type,
        name=scenario_name,
        vehicle=vehicle,
        is_simulation=True,
        is_simulated=True,
        provenance="simulated",
        affected_segments=affected_segments,
        affected_segment_ids=affected_ids,
        closed_segment_ids=closed_ids,
        connected_component_count=sim_comp,
        baseline_component_count=baseline_comp,
        disconnected_node_ids=disconnected_nodes,
        unreachable_facility_ids=unreachable_facilities,
        baseline_route=base_route,
        simulated_route=sim_route,
        route_comparison=route_comparison,
        restrictions=restrictions,
        explanation=" ".join(explanations[:2]) or f"Monsoon simulation for {scenario_name}.",
        disclaimer=_SIMULATION_DISCLAIMER,
        simulated_at=ts,
    )


def load_infrastructure_engine_cls() -> Any:
    """Lazily import Member 4 ``InfrastructureEngine`` or raise 503 ``ROUTING_SERVICE_UNAVAILABLE``."""
    try:
        infra_mod = importlib.import_module("app.routing.infrastructure.engine")
        cls = getattr(infra_mod, "InfrastructureEngine", None)
        if cls is None:
            raise ImportError("InfrastructureEngine not exported by app.routing.infrastructure.engine")
        return cls
    except Exception as exc:
        logger.info(
            "Member 4 InfrastructureEngine is unavailable in runtime environment",
            extra={"event": "infrastructure_module_unavailable", "error_type": type(exc).__name__},
        )
        raise ServiceUnavailableError(
            "GIS infrastructure analysis engine (app.routing.infrastructure.engine) "
            "is not available in this backend runtime.",
            code=ErrorCode.ROUTING_SERVICE_UNAVAILABLE,
        ) from None


def _select_entry_node_code(nodes: Sequence[Mapping[str, Any]]) -> str:
    for n in nodes:
        if n.get("is_entry_point"):
            return str(n["node_code"])
    for n in nodes:
        if n.get("node_type") != "residential_access":
            return str(n["node_code"])
    return str(nodes[0]["node_code"])


def compute_bottleneck_analysis(
    *,
    village: Mapping[str, Any],
    nodes: Sequence[Mapping[str, Any]],
    segments: Sequence[Mapping[str, Any]],
    facilities: Sequence[Mapping[str, Any]],
    residential_access: Sequence[Mapping[str, Any]],
    observations: Sequence[Mapping[str, Any]],
    suitability_records: Sequence[Mapping[str, Any]],
    scenario_id: str | None,
    public_scenario_type: PublicScenarioType,
    internal_scenario_name: str,
    scenarios_dir: Path | None,
    redact_node_ids: frozenset[str] = frozenset(),
    computed_at: datetime | None = None,
) -> BottleneckAnalysisResult:
    """Run Member 4 InfrastructureEngine bottleneck analysis on fresh DB-backed VillageRoadGraph."""
    routing_mod = load_routing_bundle()
    infra_cls = load_infrastructure_engine_cls()

    network_payload = build_member4_network_payload(
        village=village,
        nodes=nodes,
        segments=segments,
        facilities=facilities,
        residential_access=residential_access,
        observations=observations,
    )
    assessments = build_member4_suitability_dicts(suitability_records)
    road_graph = routing_mod.road_graph_builder_cls().build_from_geojson(network_payload)

    engine_kwargs: dict[str, Any] = {
        "facilities_fc": network_payload["facilities"],
        "residential_fc": network_payload["residential_access"],
        "assessments": assessments,
    }
    if scenarios_dir is not None and scenarios_dir.is_dir():
        engine_kwargs["scenarios_dir"] = scenarios_dir
    else:
        engine_kwargs["sim_config"] = {}

    infra = infra_cls(road_graph, **engine_kwargs)
    origin_node = _select_entry_node_code(nodes)

    bridges = infra.find_structural_bridges()
    junctions = infra.find_critical_junctions(
        origin_node_id=origin_node,
        vehicle=VehicleCategory.AMBULANCE.value,
        scenario=internal_scenario_name,
    )
    priorities = infra.rank_critical_roads(
        origin_node_id=origin_node,
        vehicle=VehicleCategory.AMBULANCE.value,
        scenario=internal_scenario_name,
        top=None,
    )

    structural_bridge_ids = {str(b.segment_id): b for b in bridges}
    critical_seg_ids = sorted(
        {str(b.segment_id) for b in bridges}
        | {str(p.segment_id) for p in priorities if p.category in {"critical", "high"}}
    )
    critical_node_ids = sorted(
        {str(j.node_id) for j in junctions if str(j.node_id) not in redact_node_ids}
    )

    # Determine bridge failure impacts without disclosing residential_access node IDs if redacted
    bridge_impacts: list[BridgeImpact] = []
    isolated_fac_set: set[str] = set()
    notes: dict[str, str] = {}
    node_by_res_code = {str(r["access_code"]): str(r["node_code"]) for r in residential_access}

    for p in priorities:
        sid = str(p.segment_id)
        sb = structural_bridge_ids.get(sid)
        if sb is None and p.category != "critical":
            continue
        notes[sid] = str(p.explanation)
        if sb is None:
            continue
        fail = p.failure_result
        fac_ids = sorted({str(fid) for fid in fail.newly_inaccessible_facility_ids})
        isolated_fac_set.update(fac_ids)

        sep_nodes: list[str] = []
        for comp in sb.separated_node_components:
            if origin_node not in comp:
                for nid in comp:
                    if str(nid) not in redact_node_ids:
                        sep_nodes.append(str(nid))
        # Also exclude residential node IDs linked from newly isolated access codes if redacted
        for acode in fail.newly_isolated_residential_ids:
            mapped_nid = node_by_res_code.get(str(acode))
            if mapped_nid and mapped_nid in redact_node_ids and mapped_nid in sep_nodes:
                sep_nodes.remove(mapped_nid)

        bridge_impacts.append(
            BridgeImpact(
                segment_id=sid,
                segment_name=str(p.road_name) if p.road_name else None,
                disconnected_residential_count=len(fail.newly_isolated_residential_ids),
                disconnected_facility_count=len(fac_ids),
                disconnected_facility_ids=fac_ids,
                disconnected_node_ids=sorted(set(sep_nodes)),
                note=str(fail.explanation),
            )
        )

    is_sim = scenario_id is not None
    provenance = (
        DataProvenance.SIMULATED
        if is_sim
        else DataProvenance(str(village["provenance"]))
    )

    import networkx as nx

    comp_count = int(nx.number_connected_components(infra._physical_graph))

    return BottleneckAnalysisResult(
        village_id=str(village["village_code"]),
        scenario_id=scenario_id,
        scenario_type=public_scenario_type,
        is_simulated=is_sim,
        provenance=provenance,
        connected_component_count=comp_count,
        critical_segment_ids=critical_seg_ids,
        critical_node_ids=critical_node_ids,
        isolated_facility_ids=sorted(isolated_fac_set),
        bridge_impacts=bridge_impacts,
        vulnerability_notes=notes,
        computed_at=format_utc_timestamp(computed_at or utc_now()),
    )


def compute_analytics_routing_metrics(
    *,
    village: Mapping[str, Any],
    nodes: Sequence[Mapping[str, Any]],
    segments: Sequence[Mapping[str, Any]],
    facilities: Sequence[Mapping[str, Any]],
    residential_access: Sequence[Mapping[str, Any]],
    observations: Sequence[Mapping[str, Any]],
    suitability_records: Sequence[Mapping[str, Any]],
    scenarios_dir: Path | None,
) -> tuple[list[str], list[FacilityAccessibilitySummary], BottleneckSummary]:
    """Compute Member 4 graph bottlenecks & per-facility reachability for administrator analytics."""
    routing_mod = load_routing_bundle()
    infra_cls = load_infrastructure_engine_cls()

    network_payload = build_member4_network_payload(
        village=village,
        nodes=nodes,
        segments=segments,
        facilities=facilities,
        residential_access=residential_access,
        observations=observations,
    )
    assessments = build_member4_suitability_dicts(suitability_records)
    road_graph = routing_mod.road_graph_builder_cls().build_from_geojson(network_payload)
    route_engine = routing_mod.routing_engine_cls(road_graph)

    engine_kwargs: dict[str, Any] = {
        "facilities_fc": network_payload["facilities"],
        "residential_fc": network_payload["residential_access"],
        "assessments": assessments,
    }
    if scenarios_dir is not None and scenarios_dir.is_dir():
        engine_kwargs["scenarios_dir"] = scenarios_dir
    else:
        engine_kwargs["sim_config"] = {}
    infra = infra_cls(road_graph, **engine_kwargs)

    origin_node = _select_entry_node_code(nodes)
    bridges = infra.find_structural_bridges()
    junctions = infra.find_critical_junctions(
        origin_node_id=origin_node,
        vehicle=VehicleCategory.AMBULANCE.value,
        scenario="normal",
    )
    priorities = infra.rank_critical_roads(
        origin_node_id=origin_node,
        vehicle=VehicleCategory.AMBULANCE.value,
        scenario="normal",
        top=None,
    )
    critical_seg_ids = sorted(
        {str(b.segment_id) for b in bridges}
        | {str(p.segment_id) for p in priorities if p.category in {"critical", "high"}}
    )

    import networkx as nx

    comp_count = int(nx.number_connected_components(infra._physical_graph))
    bottleneck_summary = BottleneckSummary(
        connected_component_count=comp_count,
        critical_segment_count=len(critical_seg_ids),
        critical_node_count=len({str(j.node_id) for j in junctions}),
    )

    facility_summaries: list[FacilityAccessibilitySummary] = []
    for fac in facilities:
        dest_node = str(fac["access_node_code"])
        amb_res = route_engine.vehicle_route(
            origin_node,
            dest_node,
            vehicle=VehicleCategory.AMBULANCE.value,
            assessments=assessments,
        )
        tw_res = route_engine.vehicle_route(
            origin_node,
            dest_node,
            vehicle=VehicleCategory.TWO_WHEELER.value,
            assessments=assessments,
        )

        def _reach_flag(res: Mapping[str, Any]) -> bool | None:
            st = str(res.get("status", ""))
            if st in {"route_found", "same_location"}:
                return True
            if res.get("no_route_reason") == "insufficient_evidence":
                return None
            return False

        amb_ok = _reach_flag(amb_res)
        tw_ok = _reach_flag(tw_res)
        note = str(
            amb_res.get("explanation")
            or tw_res.get("explanation")
            or "Evaluated by routing engine from village entry point."
        )
        facility_summaries.append(
            FacilityAccessibilitySummary(
                facility_id=str(fac["facility_code"]),
                name=str(fac["name"]),
                category=FacilityCategory(str(fac["category"])),
                reachable_by_ambulance=amb_ok,
                reachable_by_two_wheeler=tw_ok,
                status_note=note,
            )
        )

    return critical_seg_ids, facility_summaries, bottleneck_summary
