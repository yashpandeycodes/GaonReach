"""Pydantic v2 response schemas aligned with Phase 0B village, GIS, and observation contracts."""

from __future__ import annotations

import math
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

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
from app.schemas.common import APIResponse, PaginationMeta

VILLAGE_ID_PATTERN = r"^V-[0-9A-Za-z_-]+$"
NODE_ID_PATTERN = r"^N-[0-9A-Za-z_-]+$"
SEGMENT_ID_PATTERN = r"^R-[0-9A-Za-z_-]+$"
FACILITY_ID_PATTERN = r"^F-[0-9A-Za-z_-]+$"
LANDMARK_ID_PATTERN = r"^L-[0-9A-Za-z_-]+$"
RESIDENTIAL_ID_PATTERN = r"^H-[0-9A-Za-z_-]+$"
OBSERVATION_ID_PATTERN = r"^OBS-[0-9A-Za-z_-]+$"
SCENARIO_ID_PATTERN = r"^SC-[0-9A-Za-z_-]+$"
UTC_TS_PATTERN = r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?Z$"


def _validate_lon_lat_pair(pair: list[float]) -> list[float]:
    if len(pair) != 2:
        raise ValueError("GeoJSON coordinate pair must have exact length 2 [longitude, latitude].")
    lon, lat = pair
    if not (math.isfinite(lon) and -180.0 <= lon <= 180.0):
        raise ValueError("Longitude must be finite and between -180 and 180.")
    if not (math.isfinite(lat) and -90.0 <= lat <= 90.0):
        raise ValueError("Latitude must be finite and between -90 and 90.")
    return [float(lon), float(lat)]


class GeoJSONPoint(BaseModel):
    """WGS84 EPSG:4326 Point geometry ([longitude, latitude])."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["Point"] = "Point"
    coordinates: list[float] = Field(..., min_length=2, max_length=2)

    @field_validator("coordinates", mode="after")
    @classmethod
    def _check_coords(cls, value: list[float]) -> list[float]:
        return _validate_lon_lat_pair(value)


class GeoJSONLineString(BaseModel):
    """WGS84 EPSG:4326 LineString geometry preserving directed vertex order."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["LineString"] = "LineString"
    coordinates: list[list[float]] = Field(..., min_length=2)

    @field_validator("coordinates", mode="after")
    @classmethod
    def _check_coords(cls, value: list[list[float]]) -> list[list[float]]:
        return [_validate_lon_lat_pair(pt) for pt in value]


class CRSProperties(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Literal["EPSG:4326"] = "EPSG:4326"


class CRSObject(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["name"] = "name"
    properties: CRSProperties = Field(default_factory=CRSProperties)


class VillageBoundingBox(BaseModel):
    model_config = ConfigDict(extra="forbid")

    bbox: list[float] = Field(..., min_length=4, max_length=4)
    min_lon: float = Field(..., ge=-180.0, le=180.0)
    min_lat: float = Field(..., ge=-90.0, le=90.0)
    max_lon: float = Field(..., ge=-180.0, le=180.0)
    max_lat: float = Field(..., ge=-90.0, le=90.0)
    center: list[float] = Field(..., min_length=2, max_length=2)


class VillagePayload(BaseModel):
    """Canonical village metadata matching contracts/schemas/village.schema.json."""

    model_config = ConfigDict(extra="forbid")

    village_id: str = Field(..., pattern=VILLAGE_ID_PATTERN)
    name: str = Field(..., min_length=1)
    state: str = Field(..., min_length=1)
    country: str = Field(..., min_length=1)
    crs: Literal["EPSG:4326"] = "EPSG:4326"
    coordinate_order: list[Literal["longitude", "latitude"]] = Field(
        default_factory=lambda: ["longitude", "latitude"],
        min_length=2,
        max_length=2,
    )
    is_synthetic: bool
    provenance: DataProvenance
    disclaimer: str | None = None
    reference_timestamp: str | None = Field(default=None, pattern=UTC_TS_PATTERN)
    center: list[float] = Field(..., min_length=2, max_length=2)
    bounding_box: VillageBoundingBox
    total_road_nodes: int | None = Field(default=None, ge=0)
    total_road_segments: int | None = Field(default=None, ge=0)
    total_facilities: int | None = Field(default=None, ge=0)


class VillageListPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[VillagePayload]
    pagination: PaginationMeta


VillageDetailResponse = APIResponse[VillagePayload]
VillageListResponse = APIResponse[VillageListPayload]


class RoadNodeProperties(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(..., pattern=NODE_ID_PATTERN)
    village_id: str = Field(..., pattern=VILLAGE_ID_PATTERN)
    name: str = Field(..., min_length=1)
    node_type: NodeType
    is_entry_point: bool
    is_handover_candidate: bool
    source: str = Field(..., min_length=1)
    provenance: DataProvenance
    verification_status: HumanVerificationStatus
    is_synthetic: bool
    updated_at: str | None = Field(default=None, pattern=UTC_TS_PATTERN)


class RoadNodeFeature(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["Feature"] = "Feature"
    geometry: GeoJSONPoint
    properties: RoadNodeProperties


class RoadNodeCollection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["FeatureCollection"] = "FeatureCollection"
    name: str | None = None
    crs: CRSObject = Field(default_factory=CRSObject)
    features: list[RoadNodeFeature]


class VillageNodesPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    village_id: str = Field(..., pattern=VILLAGE_ID_PATTERN)
    nodes: RoadNodeCollection


VillageNodesResponse = APIResponse[VillageNodesPayload]


class RoadSegmentProperties(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(..., pattern=SEGMENT_ID_PATTERN)
    village_id: str = Field(..., pattern=VILLAGE_ID_PATTERN)
    name: str = Field(..., min_length=1)
    start_node_id: str = Field(..., pattern=NODE_ID_PATTERN)
    end_node_id: str = Field(..., pattern=NODE_ID_PATTERN)
    length_m: float = Field(..., gt=0.0)
    width_m: float | None = Field(default=None, gt=0.0)
    surface: RoadSurface | None = None
    road_type: RoadType
    condition: RoadCondition
    is_bidirectional: bool
    is_bridge: bool
    waterlogging_prone: bool
    drainage_quality: str | None = None
    is_closed_confirmed: bool
    source: str = Field(..., min_length=1)
    provenance: DataProvenance
    verification_status: HumanVerificationStatus
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    is_synthetic: bool
    observed_at: str | None = Field(default=None, pattern=UTC_TS_PATTERN)
    updated_at: str | None = Field(default=None, pattern=UTC_TS_PATTERN)


class RoadSegmentFeature(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["Feature"] = "Feature"
    geometry: GeoJSONLineString
    properties: RoadSegmentProperties


class RoadSegmentCollection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["FeatureCollection"] = "FeatureCollection"
    name: str | None = None
    crs: CRSObject = Field(default_factory=CRSObject)
    features: list[RoadSegmentFeature]


class VillageRoadsPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    village_id: str = Field(..., pattern=VILLAGE_ID_PATTERN)
    roads: RoadSegmentCollection
    critical_segment_ids: list[str]


VillageRoadsResponse = APIResponse[VillageRoadsPayload]


class FacilityProperties(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(..., pattern=FACILITY_ID_PATTERN)
    village_id: str = Field(..., pattern=VILLAGE_ID_PATTERN)
    name: str = Field(..., min_length=1)
    category: FacilityCategory
    access_node_id: str = Field(..., pattern=NODE_ID_PATTERN)
    description: str
    accessibility_metadata: dict[str, bool | str | int | float] = Field(default_factory=dict)
    is_operational: bool | None = None
    source: str = Field(..., min_length=1)
    provenance: DataProvenance
    verification_status: HumanVerificationStatus
    is_synthetic: bool


class FacilityFeature(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["Feature"] = "Feature"
    geometry: GeoJSONPoint
    properties: FacilityProperties


class FacilityCollection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["FeatureCollection"] = "FeatureCollection"
    name: str | None = None
    crs: CRSObject = Field(default_factory=CRSObject)
    features: list[FacilityFeature]


class VillageFacilitiesPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    village_id: str = Field(..., pattern=VILLAGE_ID_PATTERN)
    facilities: FacilityCollection


VillageFacilitiesResponse = APIResponse[VillageFacilitiesPayload]


class LandmarkProperties(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(..., pattern=LANDMARK_ID_PATTERN)
    village_id: str = Field(..., pattern=VILLAGE_ID_PATTERN)
    name: str = Field(..., min_length=1)
    local_aliases: list[str] = Field(default_factory=list)
    hindi_aliases: list[str] = Field(default_factory=list)
    category: str = Field(..., min_length=1)
    node_id: str = Field(..., pattern=NODE_ID_PATTERN)
    description: str
    source: str = Field(..., min_length=1)
    provenance: DataProvenance
    verification_status: HumanVerificationStatus
    is_synthetic: bool


class LandmarkFeature(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["Feature"] = "Feature"
    geometry: GeoJSONPoint
    properties: LandmarkProperties


class LandmarkCollection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["FeatureCollection"] = "FeatureCollection"
    name: str | None = None
    crs: CRSObject = Field(default_factory=CRSObject)
    features: list[LandmarkFeature]


class VillageLandmarksPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    village_id: str = Field(..., pattern=VILLAGE_ID_PATTERN)
    landmarks: LandmarkCollection


VillageLandmarksResponse = APIResponse[VillageLandmarksPayload]


class ResidentialAccessProperties(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(..., pattern=RESIDENTIAL_ID_PATTERN)
    village_id: str = Field(..., pattern=VILLAGE_ID_PATTERN)
    name: str = Field(..., min_length=1)
    node_id: str = Field(..., pattern=NODE_ID_PATTERN)
    cluster: str = Field(..., min_length=1)
    source: str = Field(..., min_length=1)
    provenance: DataProvenance
    verification_status: HumanVerificationStatus
    is_synthetic: bool


class ResidentialAccessFeature(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["Feature"] = "Feature"
    geometry: GeoJSONPoint
    properties: ResidentialAccessProperties


class ResidentialAccessCollection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["FeatureCollection"] = "FeatureCollection"
    name: str | None = None
    crs: CRSObject = Field(default_factory=CRSObject)
    features: list[ResidentialAccessFeature]


class VillageResidentialAccessPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    village_id: str = Field(..., pattern=VILLAGE_ID_PATTERN)
    residential_access: ResidentialAccessCollection


VillageResidentialAccessResponse = APIResponse[VillageResidentialAccessPayload]


EvidenceFreshness = Literal["fresh", "aging", "stale", "unknown"]


class RoadObservationPayload(BaseModel):
    """Sanitized public road observation aligned with evidence.schema.json."""

    model_config = ConfigDict(extra="forbid")

    observation_id: str = Field(..., pattern=OBSERVATION_ID_PATTERN)
    village_id: str = Field(..., pattern=VILLAGE_ID_PATTERN)
    segment_id: str = Field(..., pattern=SEGMENT_ID_PATTERN)
    condition: RoadCondition
    severity: SeverityLevel
    observed_at: str = Field(..., pattern=UTC_TS_PATTERN)
    source_type: ObservationSourceType
    provenance: DataProvenance
    verification_status: HumanVerificationStatus
    freshness_status: EvidenceFreshness
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    description: str
    is_sanitized: Literal[True] = True
    is_synthetic: bool
    evidence_references: list[str] = Field(default_factory=list)


class VillageObservationsPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    village_id: str = Field(..., pattern=VILLAGE_ID_PATTERN)
    reference_timestamp: str = Field(..., pattern=UTC_TS_PATTERN)
    is_synthetic: bool
    provenance: DataProvenance
    note: str | None = None
    observations: list[RoadObservationPayload]


VillageObservationsResponse = APIResponse[VillageObservationsPayload]
