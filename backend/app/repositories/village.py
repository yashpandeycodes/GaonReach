"""Async PostGIS repository for villages and read-only GIS network layers."""

from __future__ import annotations

import json
import logging
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.core.exceptions import ErrorCode, ServiceUnavailableError
from app.core.logging import LOGGER_NAME
from app.models.enums import NodeType
from app.models.facility import Facility
from app.models.landmark import Landmark
from app.models.residential_access import ResidentialAccessPoint
from app.models.road_node import RoadNode
from app.models.road_observation import RoadObservation
from app.models.road_segment import RoadSegment
from app.models.village import Village

logger = logging.getLogger(LOGGER_NAME)


@dataclass(frozen=True, slots=True)
class VillageRow:
    id: uuid.UUID
    village_code: str
    name: str
    state: str
    country_code: str
    center_geom_json: dict[str, Any]
    bounding_box: dict[str, Any] | None
    provenance: str
    is_synthetic: bool
    disclaimer: str | None
    reference_timestamp: datetime | None
    total_road_nodes: int
    total_road_segments: int
    total_facilities: int


@dataclass(frozen=True, slots=True)
class VillageIdentity:
    id: uuid.UUID
    village_code: str
    is_synthetic: bool
    provenance: str
    reference_timestamp: datetime | None


def _parse_geojson(raw_json: str) -> dict[str, Any]:
    return json.loads(raw_json)


class VillageRepository:
    """Set-based PostGIS queries scoped cleanly by external village code."""

    async def resolve_village_identity(
        self,
        session: AsyncSession,
        village_code: str,
    ) -> VillageIdentity | None:
        stmt = select(
            Village.id,
            Village.village_code,
            Village.is_synthetic,
            Village.provenance,
            Village.reference_timestamp,
        ).where(Village.village_code == village_code)
        try:
            row = (await session.execute(stmt)).first()
        except SQLAlchemyError as exc:
            logger.error(
                "Database error resolving village",
                extra={"event": "village_lookup_failed", "error_type": type(exc).__name__},
            )
            raise ServiceUnavailableError(
                "Database error while resolving village.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            ) from None
        if row is None:
            return None
        return VillageIdentity(
            id=row.id,
            village_code=row.village_code,
            is_synthetic=row.is_synthetic,
            provenance=row.provenance,
            reference_timestamp=row.reference_timestamp,
        )

    def _village_select_with_counts(self):
        node_cnt = (
            select(func.count(RoadNode.id))
            .where(RoadNode.village_id == Village.id)
            .correlate(Village)
            .scalar_subquery()
        )
        road_cnt = (
            select(func.count(RoadSegment.id))
            .where(RoadSegment.village_id == Village.id)
            .correlate(Village)
            .scalar_subquery()
        )
        fac_cnt = (
            select(func.count(Facility.id))
            .where(Facility.village_id == Village.id)
            .correlate(Village)
            .scalar_subquery()
        )
        return select(
            Village.id,
            Village.village_code,
            Village.name,
            Village.state,
            Village.country_code,
            func.extensions.ST_AsGeoJSON(Village.center_geom).label("center_geojson"),
            Village.bounding_box,
            Village.provenance,
            Village.is_synthetic,
            Village.disclaimer,
            Village.reference_timestamp,
            node_cnt.label("total_road_nodes"),
            road_cnt.label("total_road_segments"),
            fac_cnt.label("total_facilities"),
        )

    def _to_village_row(self, r: Any) -> VillageRow:
        return VillageRow(
            id=r.id,
            village_code=r.village_code,
            name=r.name,
            state=r.state,
            country_code=r.country_code,
            center_geom_json=_parse_geojson(r.center_geojson),
            bounding_box=r.bounding_box,
            provenance=r.provenance,
            is_synthetic=r.is_synthetic,
            disclaimer=r.disclaimer,
            reference_timestamp=r.reference_timestamp,
            total_road_nodes=int(r.total_road_nodes or 0),
            total_road_segments=int(r.total_road_segments or 0),
            total_facilities=int(r.total_facilities or 0),
        )

    async def list_villages(
        self,
        session: AsyncSession,
        *,
        page: int,
        page_size: int,
    ) -> tuple[list[VillageRow], int]:
        total_stmt = select(func.count(Village.id))
        list_stmt = (
            self._village_select_with_counts()
            .order_by(Village.village_code.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        try:
            total_items = int((await session.execute(total_stmt)).scalar_one())
            rows = (await session.execute(list_stmt)).all()
        except SQLAlchemyError as exc:
            logger.error(
                "Database error listing villages",
                extra={"event": "village_list_failed", "error_type": type(exc).__name__},
            )
            raise ServiceUnavailableError(
                "Database error while listing villages.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            ) from None
        return [self._to_village_row(r) for r in rows], total_items

    async def get_village_by_code(
        self,
        session: AsyncSession,
        village_code: str,
    ) -> VillageRow | None:
        stmt = self._village_select_with_counts().where(Village.village_code == village_code)
        try:
            row = (await session.execute(stmt)).first()
        except SQLAlchemyError as exc:
            logger.error(
                "Database error fetching village",
                extra={"event": "village_get_failed", "error_type": type(exc).__name__},
            )
            raise ServiceUnavailableError(
                "Database error while fetching village.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            ) from None
        return self._to_village_row(row) if row is not None else None

    async def list_nodes(
        self,
        session: AsyncSession,
        *,
        village_id: uuid.UUID,
        exclude_residential: bool,
    ) -> list[dict[str, Any]]:
        stmt = (
            select(
                RoadNode.node_code,
                RoadNode.name,
                RoadNode.node_type,
                RoadNode.is_entry_point,
                RoadNode.is_handover_candidate,
                RoadNode.source_name,
                RoadNode.provenance,
                RoadNode.verification_status,
                RoadNode.is_synthetic,
                RoadNode.updated_at,
                func.extensions.ST_AsGeoJSON(RoadNode.geom).label("geom_json"),
            )
            .where(RoadNode.village_id == village_id)
            .order_by(RoadNode.node_code.asc())
        )
        if exclude_residential:
            stmt = stmt.where(RoadNode.node_type != NodeType.RESIDENTIAL_ACCESS.value)
        try:
            rows = (await session.execute(stmt)).mappings().all()
        except SQLAlchemyError as exc:
            logger.error(
                "Database error fetching road nodes",
                extra={"event": "village_nodes_failed", "error_type": type(exc).__name__},
            )
            raise ServiceUnavailableError(
                "Database error while fetching village nodes.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            ) from None
        return [{**dict(r), "geometry": _parse_geojson(r["geom_json"])} for r in rows]

    async def list_roads(
        self,
        session: AsyncSession,
        *,
        village_id: uuid.UUID,
        condition: str | None = None,
    ) -> list[dict[str, Any]]:
        sn = aliased(RoadNode)
        en = aliased(RoadNode)
        stmt = (
            select(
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
                RoadSegment.waterlogging_prone,
                RoadSegment.drainage_quality,
                RoadSegment.is_closed_confirmed,
                RoadSegment.source_name,
                RoadSegment.provenance,
                RoadSegment.verification_status,
                RoadSegment.is_synthetic,
                RoadSegment.observed_at,
                RoadSegment.updated_at,
                func.extensions.ST_AsGeoJSON(RoadSegment.geom).label("geom_json"),
            )
            .join(
                sn,
                (RoadSegment.village_id == sn.village_id) & (RoadSegment.start_node_id == sn.id),
            )
            .join(
                en,
                (RoadSegment.village_id == en.village_id) & (RoadSegment.end_node_id == en.id),
            )
            .where(RoadSegment.village_id == village_id)
            .order_by(RoadSegment.segment_code.asc())
        )
        if condition is not None:
            stmt = stmt.where(RoadSegment.baseline_condition == condition)
        try:
            rows = (await session.execute(stmt)).mappings().all()
        except SQLAlchemyError as exc:
            logger.error(
                "Database error fetching road segments",
                extra={"event": "village_roads_failed", "error_type": type(exc).__name__},
            )
            raise ServiceUnavailableError(
                "Database error while fetching village roads.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            ) from None
        return [{**dict(r), "geometry": _parse_geojson(r["geom_json"])} for r in rows]

    async def list_facilities(
        self,
        session: AsyncSession,
        *,
        village_id: uuid.UUID,
    ) -> list[dict[str, Any]]:
        stmt = (
            select(
                Facility.facility_code,
                Facility.name,
                Facility.category,
                RoadNode.node_code.label("access_node_code"),
                Facility.description,
                Facility.accessibility_metadata,
                Facility.is_operational,
                Facility.source_name,
                Facility.provenance,
                Facility.verification_status,
                Facility.is_synthetic,
                func.extensions.ST_AsGeoJSON(Facility.geom).label("geom_json"),
            )
            .join(
                RoadNode,
                (Facility.village_id == RoadNode.village_id)
                & (Facility.access_node_id == RoadNode.id),
            )
            .where(Facility.village_id == village_id)
            .order_by(Facility.facility_code.asc())
        )
        try:
            rows = (await session.execute(stmt)).mappings().all()
        except SQLAlchemyError as exc:
            logger.error(
                "Database error fetching facilities",
                extra={"event": "village_facilities_failed", "error_type": type(exc).__name__},
            )
            raise ServiceUnavailableError(
                "Database error while fetching village facilities.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            ) from None
        return [{**dict(r), "geometry": _parse_geojson(r["geom_json"])} for r in rows]

    async def list_landmarks(
        self,
        session: AsyncSession,
        *,
        village_id: uuid.UUID,
    ) -> list[dict[str, Any]]:
        stmt = (
            select(
                Landmark.landmark_code,
                Landmark.name,
                Landmark.local_aliases,
                Landmark.hindi_aliases,
                Landmark.category,
                RoadNode.node_code.label("node_code"),
                Landmark.description,
                Landmark.source_name,
                Landmark.provenance,
                Landmark.verification_status,
                Landmark.is_synthetic,
                func.extensions.ST_AsGeoJSON(Landmark.geom).label("geom_json"),
            )
            .outerjoin(
                RoadNode,
                (Landmark.village_id == RoadNode.village_id) & (Landmark.node_id == RoadNode.id),
            )
            .where(Landmark.village_id == village_id)
            .order_by(Landmark.landmark_code.asc())
        )
        try:
            rows = (await session.execute(stmt)).mappings().all()
        except SQLAlchemyError as exc:
            logger.error(
                "Database error fetching landmarks",
                extra={"event": "village_landmarks_failed", "error_type": type(exc).__name__},
            )
            raise ServiceUnavailableError(
                "Database error while fetching village landmarks.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            ) from None
        return [{**dict(r), "geometry": _parse_geojson(r["geom_json"])} for r in rows]

    async def list_residential_access(
        self,
        session: AsyncSession,
        *,
        village_id: uuid.UUID,
    ) -> list[dict[str, Any]]:
        stmt = (
            select(
                ResidentialAccessPoint.access_code,
                ResidentialAccessPoint.restricted_label,
                ResidentialAccessPoint.cluster_name,
                RoadNode.node_code.label("node_code"),
                ResidentialAccessPoint.source_name,
                ResidentialAccessPoint.provenance,
                ResidentialAccessPoint.verification_status,
                ResidentialAccessPoint.is_synthetic,
                func.extensions.ST_AsGeoJSON(ResidentialAccessPoint.geom).label("geom_json"),
            )
            .join(
                RoadNode,
                (ResidentialAccessPoint.village_id == RoadNode.village_id)
                & (ResidentialAccessPoint.node_id == RoadNode.id),
            )
            .where(ResidentialAccessPoint.village_id == village_id)
            .order_by(ResidentialAccessPoint.access_code.asc())
        )
        try:
            rows = (await session.execute(stmt)).mappings().all()
        except SQLAlchemyError as exc:
            logger.error(
                "Database error fetching residential access points",
                extra={"event": "village_res_access_failed", "error_type": type(exc).__name__},
            )
            raise ServiceUnavailableError(
                "Database error while fetching residential access points.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            ) from None
        return [{**dict(r), "geometry": _parse_geojson(r["geom_json"])} for r in rows]

    async def list_observations(
        self,
        session: AsyncSession,
        *,
        village_id: uuid.UUID,
        segment_code: str | None = None,
    ) -> list[dict[str, Any]]:
        # Explicitly select public sanitized columns only (exclude report_id & internal FKs)
        stmt = (
            select(
                RoadObservation.observation_code,
                RoadSegment.segment_code,
                RoadObservation.condition,
                RoadObservation.severity,
                RoadObservation.observed_at,
                RoadObservation.source_type,
                RoadObservation.provenance,
                RoadObservation.verification_status,
                RoadObservation.confidence,
                RoadObservation.description,
                RoadObservation.is_synthetic,
                RoadObservation.evidence_metadata,
            )
            .join(
                RoadSegment,
                (RoadObservation.village_id == RoadSegment.village_id)
                & (RoadObservation.segment_id == RoadSegment.id),
            )
            .where(
                RoadObservation.village_id == village_id,
                RoadObservation.observation_code.is_not(None),
            )
            .order_by(
                RoadObservation.observed_at.desc(),
                RoadObservation.observation_code.asc(),
            )
        )
        if segment_code is not None:
            stmt = stmt.where(RoadSegment.segment_code == segment_code)
        try:
            rows = (await session.execute(stmt)).mappings().all()
        except SQLAlchemyError as exc:
            logger.error(
                "Database error fetching public observations",
                extra={"event": "village_observations_failed", "error_type": type(exc).__name__},
            )
            raise ServiceUnavailableError(
                "Database error while fetching road observations.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            ) from None
        return [dict(r) for r in rows]
