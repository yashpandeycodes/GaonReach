"""Tests verifying ORM enums and fields match Phase 0B contracts and GIS datasets."""

from __future__ import annotations

import json
from pathlib import Path

import app.models  # noqa: F401
from app.database.base import Base
from app.models.enums import (
    DataProvenance,
    FacilityCategory,
    HumanVerificationStatus,
    MediaAttachmentStatus,
    MediaKind,
    NodeType,
    ReportWorkflowStatus,
    RoadCondition,
    RoadSurface,
    RoadType,
    RoutingOutcome,
    SeverityLevel,
    SimulationScenarioType,
    UserRole,
    VehicleCategory,
    VerificationDecision,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
SCHEMAS_DIR = REPO_ROOT / "contracts" / "schemas"


def _load_common_defs() -> dict:
    return json.loads((SCHEMAS_DIR / "common.schema.json").read_text(encoding="utf-8"))["$defs"]


def test_orm_enums_match_phase0b_contract_schemas() -> None:
    defs = _load_common_defs()

    assert {m.value for m in UserRole} == set(defs["UserRole"]["enum"])
    assert {m.value for m in VehicleCategory} == set(defs["VehicleCategory"]["enum"])
    assert {m.value for m in RoadCondition} == set(defs["RoadCondition"]["enum"])
    assert {m.value for m in RoadSurface} == set(defs["RoadSurface"]["enum"])
    assert {m.value for m in RoadType} == set(defs["RoadType"]["enum"])
    assert {m.value for m in NodeType} == set(defs["NodeType"]["enum"])
    assert {m.value for m in DataProvenance} == set(defs["DataProvenance"]["enum"])
    assert {m.value for m in HumanVerificationStatus} == set(
        defs["HumanVerificationStatus"]["enum"]
    )
    assert {m.value for m in ReportWorkflowStatus} == set(
        defs["ReportWorkflowStatus"]["enum"]
    )
    public_scenarios = set(defs["SimulationScenarioType"]["enum"])
    gis_runtime_scenarios = {
        "normal",
        "light_rain",
        "moderate_rain",
        "heavy_rain",
        "extreme_rain",
        "localized_waterlogging",
        "bridge_closure",
        "restricted_final_lane",
        "custom_closure",
    }
    storage_scenarios = {m.value for m in SimulationScenarioType}
    assert public_scenarios <= storage_scenarios
    assert gis_runtime_scenarios <= storage_scenarios
    assert storage_scenarios == (public_scenarios | gis_runtime_scenarios)
    assert len(storage_scenarios) == len(SimulationScenarioType) == 10
    assert {m.value for m in SeverityLevel} == set(defs["SeverityLevel"]["enum"])

    fac_defs = json.loads((SCHEMAS_DIR / "facility.schema.json").read_text(encoding="utf-8"))["$defs"]
    assert {m.value for m in FacilityCategory} == set(fac_defs["FacilityCategory"]["enum"])

    media_defs = json.loads((SCHEMAS_DIR / "media.schema.json").read_text(encoding="utf-8"))["$defs"]
    assert {m.value for m in MediaKind} == set(media_defs["MediaKind"]["enum"])
    assert {m.value for m in MediaAttachmentStatus} == set(
        media_defs["MediaUploadRecord"]["properties"]["attachment_status"]["enum"]
    )

    verif_defs = json.loads(
        (SCHEMAS_DIR / "verification.schema.json").read_text(encoding="utf-8")
    )["$defs"]
    assert {m.value for m in VerificationDecision} == set(
        verif_defs["VerificationDecision"]["enum"]
    )

    routing_defs = json.loads((SCHEMAS_DIR / "routing.schema.json").read_text(encoding="utf-8"))["$defs"]
    assert {m.value for m in RoutingOutcome} == set(
        routing_defs["RouteCalculateResult"]["properties"]["status"]["enum"]
    )


def test_gis_external_identifiers_and_nullable_columns_preserved() -> None:
    road_cols = Base.metadata.tables["road_segments"].columns
    assert road_cols["segment_code"].nullable is False
    assert road_cols["width_m"].nullable is True
    assert road_cols["surface"].nullable is True
    assert road_cols["drainage_quality"].nullable is True
    assert road_cols["length_m"].nullable is False

    node_cols = Base.metadata.tables["road_nodes"].columns
    assert node_cols["node_code"].nullable is False
    assert node_cols["is_entry_point"].nullable is False
    assert node_cols["is_handover_candidate"].nullable is False

    route_cols = Base.metadata.tables["route_history"].columns
    assert route_cols["total_distance_m"].nullable is True
    assert route_cols["estimated_duration_s"].nullable is True
    assert route_cols["recommended_route_snapshot"].nullable is True
