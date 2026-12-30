"""Async PostGIS repository assembling authoritative network inputs and persisting routing/sim history."""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.core.exceptions import ErrorCode, NotFoundError, ServiceUnavailableError
from app.models.ai_analysis import AIAnalysis
from app.models.enums import AIAnalysisStatus, AIAnalysisType, NodeType
from app.models.facility import Facility
from app.models.landmark import Landmark
from app.models.report import Report
from app.models.residential_access import ResidentialAccessPoint
from app.models.road_node import RoadNode
from app.models.road_observation import RoadObservation
from app.models.road_segment import RoadSegment
from app.models.route_history import RouteHistory
from app.models.simulation_history import SimulationHistory
from app.models.village import Village


@dataclass(frozen=True, slots=True)
class VillageRoutingBundle:
    """Complete authoritative village GIS & evidence dataset loaded in set-based SQL queries."""

    village: dict[str, Any]
    nodes: list[dict[str, Any]]
    segments: list[dict[str, Any]]
    facilities: list[dict[str, Any]]
    landmarks: list[dict[str, Any]]
    residential_access: list[dict[str, Any]]
    observations: list[dict[str, Any]]
    node_uuid_by_code: dict[str, uuid.UUID]
    node_by_code: dict[str, dict[str, Any]]
    segment_codes: set[str]
    residential_node_codes: frozenset[str]
    suitability_records: list[dict[str, Any]]


class RoutingRepository:
    """Set-based PostgreSQL queries and immutable audit history persistence for Phase 7."""

    async def load_village_routing_bundle(
        self,
        session: AsyncSession,
        *,
        village_code: str,
    ) -> VillageRoutingBundle:
        """Load complete road network, facilities, residential nodes, and evidence without N+1 queries."""
        try:
            v_row = (
                await session.execute(
                    select(
                        Village.id,
                        Village.village_code,
                        Village.name,
                        Village.provenance,
                        Village.is_synthetic,
                    ).where(Village.village_code == village_code)
                )
            ).first()
            if v_row is None:
                raise NotFoundError(f"Village {village_code!r} was not found.")
            village_id = v_row.id

            node_rows = (
                await session.execute(
                    select(
                        RoadNode.id,
                        RoadNode.node_code,
                        RoadNode.name,
                        RoadNode.node_type,
                        RoadNode.is_entry_point,
                        RoadNode.is_handover_candidate,
                        RoadNode.source_name,
                        RoadNode.provenance,
                        RoadNode.verification_status,
                        func.extensions.ST_X(RoadNode.geom).label("lon"),
                        func.extensions.ST_Y(RoadNode.geom).label("lat"),
                    )
                    .where(RoadNode.village_id == village_id)
                    .order_by(RoadNode.node_code.asc())
                )
            ).mappings().all()

            sn = aliased(RoadNode)
            en = aliased(RoadNode)
            seg_rows = (
                await session.execute(
                    select(
                        RoadSegment.id,
                        RoadSegment.segment_code,
                        RoadSegment.name,
                        sn.node_code.label("start_node_code"),
                        en.node_code.label("end_node_code"),
                        RoadSegment.length_m,
                        RoadSegment.width_m,
                        RoadSegment.surface,
                        RoadSegment.road_type,
                        RoadSegment.baseline_condition,
                        RoadSegment.is_bidirectional,
                        RoadSegment.is_bridge,
                        RoadSegment.is_closed_confirmed,
                        RoadSegment.waterlogging_prone,
                        RoadSegment.drainage_quality,
                        RoadSegment.source_name,
                        RoadSegment.provenance,
                        RoadSegment.verification_status,
                        RoadSegment.observed_at,
                        func.extensions.ST_AsGeoJSON(RoadSegment.geom).label("geom_json"),
                    )
                    .join(sn, (RoadSegment.village_id == sn.village_id) & (RoadSegment.start_node_id == sn.id))
                    .join(en, (RoadSegment.village_id == en.village_id) & (RoadSegment.end_node_id == en.id))
                    .where(RoadSegment.village_id == village_id)
                    .order_by(RoadSegment.segment_code.asc())
                )
            ).mappings().all()

            fac_rows = (
                await session.execute(
                    select(
                        Facility.facility_code,
                        Facility.name,
                        Facility.category,
                        RoadNode.node_code.label("access_node_code"),
                        func.extensions.ST_X(Facility.geom).label("lon"),
                        func.extensions.ST_Y(Facility.geom).label("lat"),
                    )
                    .join(RoadNode, (Facility.village_id == RoadNode.village_id) & (Facility.access_node_id == RoadNode.id))
                    .where(Facility.village_id == village_id)
                    .order_by(Facility.facility_code.asc())
                )
            ).mappings().all()

            lmk_rows = (
                await session.execute(
                    select(
                        Landmark.landmark_code,
                        Landmark.name,
                        RoadNode.node_code.label("node_code"),
                        func.extensions.ST_X(Landmark.geom).label("lon"),
                        func.extensions.ST_Y(Landmark.geom).label("lat"),
                    )
                    .outerjoin(RoadNode, (Landmark.village_id == RoadNode.village_id) & (Landmark.node_id == RoadNode.id))
                    .where(Landmark.village_id == village_id)
                    .order_by(Landmark.landmark_code.asc())
                )
            ).mappings().all()

            res_rows = (
                await session.execute(
                    select(
                        ResidentialAccessPoint.access_code,
                        ResidentialAccessPoint.cluster_name,
                        RoadNode.node_code.label("node_code"),
                        ResidentialAccessPoint.is_synthetic,
                        func.extensions.ST_X(ResidentialAccessPoint.geom).label("lon"),
                        func.extensions.ST_Y(ResidentialAccessPoint.geom).label("lat"),
                    )
                    .join(
                        RoadNode,
                        (ResidentialAccessPoint.village_id == RoadNode.village_id)
                        & (ResidentialAccessPoint.node_id == RoadNode.id),
                    )
                    .where(ResidentialAccessPoint.village_id == village_id)
                    .order_by(ResidentialAccessPoint.access_code.asc())
                )
            ).mappings().all()

            obs_rows = (
                await session.execute(
                    select(
                        RoadObservation.observation_code,
                        RoadSegment.segment_code,
                        RoadObservation.condition,
                        RoadObservation.severity,
                        RoadObservation.confidence,
                        RoadObservation.verification_status,
                        RoadObservation.provenance,
                        RoadObservation.observed_at,
                    )
                    .join(
                        RoadSegment,
                        (RoadObservation.village_id == RoadSegment.village_id)
                        & (RoadObservation.segment_id == RoadSegment.id),
                    )
                    .where(RoadObservation.village_id == village_id)
                    .order_by(RoadObservation.observed_at.desc())
                )
            ).mappings().all()

            # Latest completed AI passability analyses joined with report's segment
            ai_pass_rows = (
                await session.execute(
                    select(AIAnalysis.structured_payload)
                    .join(Report, AIAnalysis.report_id == Report.id)
                    .where(
                        Report.village_id == village_id,
                        AIAnalysis.analysis_type == AIAnalysisType.PASSABILITY.value,
                        AIAnalysis.status == AIAnalysisStatus.COMPLETED.value,
                        AIAnalysis.structured_payload.is_not(None),
                    )
                    .order_by(AIAnalysis.completed_at.desc())
                )
            ).scalars().all()
        except NotFoundError:
            raise
        except SQLAlchemyError as exc:
            raise ServiceUnavailableError(
                "Database error loading village road network for routing.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            ) from exc

        latest_obs_by_seg: dict[str, dict[str, Any]] = {}
        for o in obs_rows:
            scode = str(o["segment_code"])
            if scode not in latest_obs_by_seg:
                latest_obs_by_seg[scode] = dict(o)

        nodes_list: list[dict[str, Any]] = []
        node_uuid_by_code: dict[str, uuid.UUID] = {}
        node_by_code: dict[str, dict[str, Any]] = {}
        res_node_codes: set[str] = set()
        for n in node_rows:
            nc = str(n["node_code"])
            entry = {
                "id": n["id"],
                "node_code": nc,
                "name": str(n["name"]),
                "node_type": str(n["node_type"]),
                "is_entry_point": bool(n["is_entry_point"]),
                "is_handover_candidate": bool(n["is_handover_candidate"]),
                "source_name": n["source_name"],
                "provenance": str(n["provenance"]),
                "verification_status": str(n["verification_status"]),
                "coordinates": [float(n["lon"]), float(n["lat"])],
            }
            nodes_list.append(entry)
            node_uuid_by_code[nc] = n["id"]
            node_by_code[nc] = entry
            if entry["node_type"] == NodeType.RESIDENTIAL_ACCESS.value:
                res_node_codes.add(nc)

        for r in res_rows:
            res_node_codes.add(str(r["node_code"]))

        segments_list: list[dict[str, Any]] = []
        segment_codes: set[str] = set()
        for s in seg_rows:
            sc = str(s["segment_code"])
            segment_codes.add(sc)
            geom = json.loads(s["geom_json"])
            latest_obs = latest_obs_by_seg.get(sc)
            segments_list.append(
                {
                    "id": s["id"],
                    "segment_code": sc,
                    "name": str(s["name"]),
                    "start_node_code": str(s["start_node_code"]),
                    "end_node_code": str(s["end_node_code"]),
                    "length_m": float(s["length_m"]),
                    "width_m": float(s["width_m"]) if s["width_m"] is not None else None,
                    "surface": s["surface"],
                    "road_type": str(s["road_type"]),
                    "baseline_condition": str(s["baseline_condition"]),
                    "effective_condition": (
                        str(latest_obs["condition"]) if latest_obs else str(s["baseline_condition"])
                    ),
                    "effective_confidence": latest_obs["confidence"] if latest_obs else None,
                    "effective_observed_at": (
                        latest_obs["observed_at"] if latest_obs else s["observed_at"]
                    ),
                    "is_bidirectional": bool(s["is_bidirectional"]),
                    "is_bridge": bool(s["is_bridge"]),
                    "is_closed_confirmed": bool(s["is_closed_confirmed"]),
                    "waterlogging_prone": bool(s["waterlogging_prone"]),
                    "drainage_quality": s["drainage_quality"],
                    "source_name": s["source_name"],
                    "provenance": str(s["provenance"]),
                    "verification_status": str(s["verification_status"]),
                    "coordinates": geom["coordinates"],
                }
            )

        suitability_records: list[dict[str, Any]] = [
            dict(p) for p in ai_pass_rows if isinstance(p, dict) and p.get("segment_id") and p.get("vehicle")
        ]

        return VillageRoutingBundle(
            village={
                "id": v_row.id,
                "village_code": str(v_row.village_code),
                "name": str(v_row.name),
                "provenance": str(v_row.provenance),
                "is_synthetic": bool(v_row.is_synthetic),
            },
            nodes=nodes_list,
            segments=segments_list,
            facilities=[
                {
                    "facility_code": str(f["facility_code"]),
                    "name": str(f["name"]),
                    "category": str(f["category"]),
                    "access_node_code": str(f["access_node_code"]),
                    "coordinates": [float(f["lon"]), float(f["lat"])],
                }
                for f in fac_rows
            ],
            landmarks=[
                {
                    "landmark_code": str(l["landmark_code"]),
                    "name": str(l["name"]),
                    "node_code": str(l["node_code"]) if l["node_code"] else None,
                    "coordinates": [float(l["lon"]), float(l["lat"])],
                }
                for l in lmk_rows
            ],
            residential_access=[
                {
                    "access_code": str(r["access_code"]),
                    "cluster_name": str(r["cluster_name"]),
                    "node_code": str(r["node_code"]),
                    "is_synthetic": bool(r["is_synthetic"]),
                    "coordinates": [float(r["lon"]), float(r["lat"])],
                }
                for r in res_rows
            ],
            observations=[dict(o) for o in obs_rows],
            node_uuid_by_code=node_uuid_by_code,
            node_by_code=node_by_code,
            segment_codes=segment_codes,
            residential_node_codes=frozenset(res_node_codes),
            suitability_records=suitability_records,
        )

    async def save_route_history(
        self,
        session: AsyncSession,
        *,
        requester_id: uuid.UUID | None,
        village_id: uuid.UUID,
        vehicle_category: str,
        origin_node_id: uuid.UUID | None,
        destination_node_id: uuid.UUID | None,
        outcome: str,
        total_distance_m: float | None,
        estimated_duration_s: float | None,
        recommended_route_snapshot: dict[str, Any] | None,
        alternatives_snapshot: list[dict[str, Any]],
        handover_snapshot: dict[str, Any] | None,
        algorithm_metadata: dict[str, Any] | None,
        contains_residential_access: bool,
    ) -> None:
        """Persist route or handover execution history (never invoked on unavailable engine)."""
        row = RouteHistory(
            requester_id=requester_id,
            village_id=village_id,
            vehicle_category=vehicle_category,
            origin_node_id=origin_node_id,
            destination_node_id=destination_node_id,
            outcome=outcome,
            total_distance_m=total_distance_m,
            estimated_duration_s=estimated_duration_s,
            recommended_route_snapshot=recommended_route_snapshot,
            alternatives_snapshot=alternatives_snapshot,
            handover_snapshot=handover_snapshot,
            algorithm_metadata=algorithm_metadata,
            contains_residential_access=contains_residential_access,
        )
        session.add(row)
        try:
            await session.commit()
        except SQLAlchemyError as exc:
            await session.rollback()
            raise ServiceUnavailableError(
                "Database error recording route calculation history.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            ) from exc

    async def save_simulation_history(
        self,
        session: AsyncSession,
        *,
        requester_id: uuid.UUID | None,
        village_id: uuid.UUID,
        scenario_code: str | None,
        scenario_type: str,
        is_preset: bool,
        vehicle_category: str,
        origin_node_id: uuid.UUID | None,
        destination_node_id: uuid.UUID | None,
        parameters: dict[str, Any],
        affected_segments_snapshot: list[dict[str, Any]],
        baseline_result_snapshot: dict[str, Any] | None,
        simulated_result_snapshot: dict[str, Any],
        disconnected_destinations_snapshot: dict[str, Any],
        comparison_metrics: dict[str, Any] | None,
    ) -> None:
        """Append immutable Monsoon Reachability Simulator execution history."""
        row = SimulationHistory(
            requester_id=requester_id,
            village_id=village_id,
            scenario_code=scenario_code,
            scenario_type=scenario_type,
            is_preset=is_preset,
            vehicle_category=vehicle_category,
            origin_node_id=origin_node_id,
            destination_node_id=destination_node_id,
            parameters=parameters,
            affected_segments_snapshot=affected_segments_snapshot,
            baseline_result_snapshot=baseline_result_snapshot,
            simulated_result_snapshot=simulated_result_snapshot,
            disconnected_destinations_snapshot=disconnected_destinations_snapshot,
            comparison_metrics=comparison_metrics,
            provenance="simulated",
            is_simulated=True,
        )
        session.add(row)
        try:
            await session.commit()
        except SQLAlchemyError as exc:
            await session.rollback()
            raise ServiceUnavailableError(
                "Database error recording simulation history.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            ) from exc
