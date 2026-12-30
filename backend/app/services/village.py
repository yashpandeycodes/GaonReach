"""Domain orchestration and contract mapping for Phase 4 village and GIS APIs."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models.enums import (
    DataProvenance,
    FacilityCategory,
    HumanVerificationStatus,
    NodeType,
    ObservationSourceType,
    RoadCondition,
    RoadSurface,
    RoadType,
    SeverityLevel,
)
from app.repositories.village import VillageIdentity, VillageRepository, VillageRow
from app.schemas.common import build_pagination_meta, format_utc_timestamp
from app.schemas.villages import (
    CRSObject,
    EvidenceFreshness,
    FacilityCollection,
    FacilityFeature,
    FacilityProperties,
    GeoJSONLineString,
    GeoJSONPoint,
    LandmarkCollection,
    LandmarkFeature,
    LandmarkProperties,
    ResidentialAccessCollection,
    ResidentialAccessFeature,
    ResidentialAccessProperties,
    RoadNodeCollection,
    RoadNodeFeature,
    RoadNodeProperties,
    RoadObservationPayload,
    RoadSegmentCollection,
    RoadSegmentFeature,
    RoadSegmentProperties,
    VillageBoundingBox,
    VillageFacilitiesPayload,
    VillageLandmarksPayload,
    VillageListPayload,
    VillageNodesPayload,
    VillageObservationsPayload,
    VillagePayload,
    VillageResidentialAccessPayload,
    VillageRoadsPayload,
)

_ALLOWED_FRESHNESS: frozenset[str] = frozenset({"fresh", "aging", "stale", "unknown"})
_CRITICAL_CONDITIONS: frozenset[str] = frozenset(
    {
        RoadCondition.WATERLOGGING.value,
        RoadCondition.OBSTRUCTION.value,
        RoadCondition.DAMAGED.value,
    }
)


def _format_country_label(country_code: str) -> str:
    if country_code.upper() == "IN":
        return "India"
    return country_code


def _build_village_payload(row: VillageRow) -> VillagePayload:
    coords = row.center_geom_json["coordinates"]
    raw_bbox = row.bounding_box or {}
    bbox_vals = raw_bbox.get("bbox")
    if isinstance(bbox_vals, list) and len(bbox_vals) == 4:
        min_lon, min_lat, max_lon, max_lat = (
            float(bbox_vals[0]),
            float(bbox_vals[1]),
            float(bbox_vals[2]),
            float(bbox_vals[3]),
        )
    else:
        min_lon = float(raw_bbox.get("min_lon", coords[0]))
        min_lat = float(raw_bbox.get("min_lat", coords[1]))
        max_lon = float(raw_bbox.get("max_lon", coords[0]))
        max_lat = float(raw_bbox.get("max_lat", coords[1]))
        bbox_vals = [min_lon, min_lat, max_lon, max_lat]

    bbox_center = raw_bbox.get("center")
    if not (isinstance(bbox_center, list) and len(bbox_center) == 2):
        bbox_center = [float(coords[0]), float(coords[1])]

    return VillagePayload(
        village_id=row.village_code,
        name=row.name,
        state=row.state,
        country=_format_country_label(row.country_code),
        crs="EPSG:4326",
        coordinate_order=["longitude", "latitude"],
        is_synthetic=row.is_synthetic,
        provenance=DataProvenance(row.provenance),
        disclaimer=row.disclaimer,
        reference_timestamp=(
            format_utc_timestamp(row.reference_timestamp)
            if row.reference_timestamp is not None
            else None
        ),
        center=[float(coords[0]), float(coords[1])],
        bounding_box=VillageBoundingBox(
            bbox=[float(x) for x in bbox_vals],
            min_lon=min_lon,
            min_lat=min_lat,
            max_lon=max_lon,
            max_lat=max_lat,
            center=[float(bbox_center[0]), float(bbox_center[1])],
        ),
        total_road_nodes=row.total_road_nodes,
        total_road_segments=row.total_road_segments,
        total_facilities=row.total_facilities,
    )


def _derive_freshness_status(
    *,
    evidence_metadata: dict[str, Any] | None,
    observed_at: datetime,
    reference_ts: datetime,
) -> EvidenceFreshness:
    if isinstance(evidence_metadata, dict):
        raw_fresh = evidence_metadata.get("freshness_status")
        if isinstance(raw_fresh, str) and raw_fresh in _ALLOWED_FRESHNESS:
            return raw_fresh  # type: ignore[return-value]
        if evidence_metadata.get("raw_verification_state") == "stale":
            return "stale"

    age_days = (reference_ts - observed_at).total_seconds() / 86400.0
    if age_days <= 3.0:
        return "fresh"
    if age_days <= 14.0:
        return "aging"
    return "stale"


class VillageService:
    """Service layer converting PostGIS models to canonical contract payloads."""

    def __init__(self, repo: VillageRepository | None = None) -> None:
        self._repo = repo or VillageRepository()

    async def get_village_identity_or_404(
        self,
        session: AsyncSession,
        village_code: str,
    ) -> VillageIdentity:
        ident = await self._repo.resolve_village_identity(session, village_code)
        if ident is None:
            raise NotFoundError(f"Village {village_code!r} was not found.")
        return ident

    async def list_villages(
        self,
        session: AsyncSession,
        *,
        page: int,
        page_size: int,
    ) -> VillageListPayload:
        rows, total_items = await self._repo.list_villages(
            session, page=page, page_size=page_size
        )
        return VillageListPayload(
            items=[_build_village_payload(r) for r in rows],
            pagination=build_pagination_meta(
                page=page, page_size=page_size, total_items=total_items
            ),
        )

    async def get_village(
        self,
        session: AsyncSession,
        *,
        village_code: str,
    ) -> VillagePayload:
        row = await self._repo.get_village_by_code(session, village_code)
        if row is None:
            raise NotFoundError(f"Village {village_code!r} was not found.")
        return _build_village_payload(row)

    async def list_nodes(
        self,
        session: AsyncSession,
        *,
        village: VillageIdentity,
        include_residential: bool,
    ) -> VillageNodesPayload:
        exclude_residential = (not include_residential) and (not village.is_synthetic)
        rows = await self._repo.list_nodes(
            session,
            village_id=village.id,
            exclude_residential=exclude_residential,
        )
        features = [
            RoadNodeFeature(
                geometry=GeoJSONPoint(coordinates=r["geometry"]["coordinates"]),
                properties=RoadNodeProperties(
                    id=r["node_code"],
                    village_id=village.village_code,
                    name=r["name"],
                    node_type=NodeType(r["node_type"]),
                    is_entry_point=bool(r["is_entry_point"]),
                    is_handover_candidate=bool(r["is_handover_candidate"]),
                    source=r["source_name"] or r["provenance"],
                    provenance=DataProvenance(r["provenance"]),
                    verification_status=HumanVerificationStatus(r["verification_status"]),
                    is_synthetic=bool(r["is_synthetic"]),
                    updated_at=(
                        format_utc_timestamp(r["updated_at"])
                        if r["updated_at"] is not None
                        else None
                    ),
                ),
            )
            for r in rows
        ]
        return VillageNodesPayload(
            village_id=village.village_code,
            nodes=RoadNodeCollection(
                name=f"{village.village_code.lower()}_nodes",
                crs=CRSObject(),
                features=features,
            ),
        )

    async def list_roads(
        self,
        session: AsyncSession,
        *,
        village_code: str,
        condition: RoadCondition | None = None,
    ) -> VillageRoadsPayload:
        village = await self.get_village_identity_or_404(session, village_code)
        rows = await self._repo.list_roads(
            session,
            village_id=village.id,
            condition=condition.value if condition is not None else None,
        )
        features: list[RoadSegmentFeature] = []
        critical_ids: list[str] = []
        for r in rows:
            seg_code = str(r["segment_code"])
            cond_val = str(r["baseline_condition"])
            is_closed = bool(r["is_closed_confirmed"])
            is_critical = (
                is_closed
                or cond_val in _CRITICAL_CONDITIONS
                or (bool(r["is_bridge"]) and bool(r["waterlogging_prone"]))
            )
            if is_critical:
                critical_ids.append(seg_code)

            features.append(
                RoadSegmentFeature(
                    geometry=GeoJSONLineString(coordinates=r["geometry"]["coordinates"]),
                    properties=RoadSegmentProperties(
                        id=seg_code,
                        village_id=village.village_code,
                        name=r["name"],
                        start_node_id=r["start_node_code"],
                        end_node_id=r["end_node_code"],
                        length_m=float(r["length_m"]),
                        width_m=float(r["width_m"]) if r["width_m"] is not None else None,
                        surface=RoadSurface(r["surface"]) if r["surface"] is not None else None,
                        road_type=RoadType(r["road_type"]),
                        condition=RoadCondition(cond_val),
                        is_bidirectional=bool(r["is_bidirectional"]),
                        is_bridge=bool(r["is_bridge"]),
                        waterlogging_prone=bool(r["waterlogging_prone"]),
                        drainage_quality=r["drainage_quality"],
                        is_closed_confirmed=is_closed,
                        source=r["source_name"] or r["provenance"],
                        provenance=DataProvenance(r["provenance"]),
                        verification_status=HumanVerificationStatus(r["verification_status"]),
                        confidence=None,  # RoadSegment base rows do not store fabricated AI confidence
                        is_synthetic=bool(r["is_synthetic"]),
                        observed_at=(
                            format_utc_timestamp(r["observed_at"])
                            if r["observed_at"] is not None
                            else None
                        ),
                        updated_at=(
                            format_utc_timestamp(r["updated_at"])
                            if r["updated_at"] is not None
                            else None
                        ),
                    ),
                )
            )
        return VillageRoadsPayload(
            village_id=village.village_code,
            roads=RoadSegmentCollection(
                name=f"{village.village_code.lower()}_roads",
                crs=CRSObject(),
                features=features,
            ),
            critical_segment_ids=critical_ids,
        )

    async def list_facilities(
        self,
        session: AsyncSession,
        *,
        village_code: str,
    ) -> VillageFacilitiesPayload:
        village = await self.get_village_identity_or_404(session, village_code)
        rows = await self._repo.list_facilities(session, village_id=village.id)
        features = [
            FacilityFeature(
                geometry=GeoJSONPoint(coordinates=r["geometry"]["coordinates"]),
                properties=FacilityProperties(
                    id=r["facility_code"],
                    village_id=village.village_code,
                    name=r["name"],
                    category=FacilityCategory(r["category"]),
                    access_node_id=r["access_node_code"],
                    description=r["description"] or "",
                    accessibility_metadata=dict(r["accessibility_metadata"] or {}),
                    is_operational=r["is_operational"],
                    source=r["source_name"] or r["provenance"],
                    provenance=DataProvenance(r["provenance"]),
                    verification_status=HumanVerificationStatus(r["verification_status"]),
                    is_synthetic=bool(r["is_synthetic"]),
                ),
            )
            for r in rows
        ]
        return VillageFacilitiesPayload(
            village_id=village.village_code,
            facilities=FacilityCollection(
                name=f"{village.village_code.lower()}_facilities",
                crs=CRSObject(),
                features=features,
            ),
        )

    async def list_landmarks(
        self,
        session: AsyncSession,
        *,
        village_code: str,
    ) -> VillageLandmarksPayload:
        village = await self.get_village_identity_or_404(session, village_code)
        rows = await self._repo.list_landmarks(session, village_id=village.id)
        features = [
            LandmarkFeature(
                geometry=GeoJSONPoint(coordinates=r["geometry"]["coordinates"]),
                properties=LandmarkProperties(
                    id=r["landmark_code"],
                    village_id=village.village_code,
                    name=r["name"],
                    local_aliases=list(r["local_aliases"] or []),
                    hindi_aliases=list(r["hindi_aliases"] or []),
                    category=r["category"],
                    node_id=r["node_code"],
                    description=r["description"] or "",
                    source=r["source_name"] or r["provenance"],
                    provenance=DataProvenance(r["provenance"]),
                    verification_status=HumanVerificationStatus(r["verification_status"]),
                    is_synthetic=bool(r["is_synthetic"]),
                ),
            )
            for r in rows
            if r["node_code"] is not None
        ]
        return VillageLandmarksPayload(
            village_id=village.village_code,
            landmarks=LandmarkCollection(
                name=f"{village.village_code.lower()}_landmarks",
                crs=CRSObject(),
                features=features,
            ),
        )

    async def list_residential_access(
        self,
        session: AsyncSession,
        *,
        village_code: str,
    ) -> VillageResidentialAccessPayload:
        village = await self.get_village_identity_or_404(session, village_code)
        rows = await self._repo.list_residential_access(session, village_id=village.id)
        features = [
            ResidentialAccessFeature(
                geometry=GeoJSONPoint(coordinates=r["geometry"]["coordinates"]),
                properties=ResidentialAccessProperties(
                    id=r["access_code"],
                    village_id=village.village_code,
                    name=r["restricted_label"],
                    node_id=r["node_code"],
                    cluster=r["cluster_name"],
                    source=r["source_name"] or r["provenance"],
                    provenance=DataProvenance(r["provenance"]),
                    verification_status=HumanVerificationStatus(r["verification_status"]),
                    is_synthetic=bool(r["is_synthetic"]),
                ),
            )
            for r in rows
        ]
        return VillageResidentialAccessPayload(
            village_id=village.village_code,
            residential_access=ResidentialAccessCollection(
                name=f"{village.village_code.lower()}_residential_access",
                crs=CRSObject(),
                features=features,
            ),
        )

    async def list_observations(
        self,
        session: AsyncSession,
        *,
        village_code: str,
        segment_code: str | None = None,
    ) -> VillageObservationsPayload:
        village = await self.get_village_identity_or_404(session, village_code)
        ref_ts = village.reference_timestamp or datetime.now(timezone.utc)
        rows = await self._repo.list_observations(
            session,
            village_id=village.id,
            segment_code=segment_code,
        )
        observations = [
            RoadObservationPayload(
                observation_id=r["observation_code"],
                village_id=village.village_code,
                segment_id=r["segment_code"],
                condition=RoadCondition(r["condition"]),
                severity=SeverityLevel(r["severity"]),
                observed_at=format_utc_timestamp(r["observed_at"]),
                source_type=ObservationSourceType(r["source_type"]),
                provenance=DataProvenance(r["provenance"]),
                verification_status=HumanVerificationStatus(r["verification_status"]),
                freshness_status=_derive_freshness_status(
                    evidence_metadata=r["evidence_metadata"],
                    observed_at=r["observed_at"],
                    reference_ts=ref_ts,
                ),
                confidence=float(r["confidence"]) if r["confidence"] is not None else None,
                description=r["description"],
                is_sanitized=True,
                is_synthetic=bool(r["is_synthetic"]),
                evidence_references=[],
            )
            for r in rows
        ]
        return VillageObservationsPayload(
            village_id=village.village_code,
            reference_timestamp=format_utc_timestamp(ref_ts),
            is_synthetic=village.is_synthetic,
            provenance=DataProvenance(village.provenance),
            note=(
                "Synthetic baseline observations separated from permanent road geometry."
                if village.is_synthetic
                else "Sanitized public road observations."
            ),
            observations=observations,
        )
