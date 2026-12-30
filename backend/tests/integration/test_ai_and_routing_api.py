"""Deferred offline regression tests for Phase 6 (AI) and Phase 7 (Routing/Simulation).

Covers authorization boundaries, AI normalization, suitability mappings, outcome mappings,
simulation isolation/allowlist, unavailable teammate dependencies, and media reconciliation.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.exceptions import (
    BadRequestError,
    ForbiddenError,
    ServiceUnavailableError,
    UnauthenticatedError,
)
from app.integrations.intelligence_adapter import (
    map_intelligence_condition,
    map_intelligence_passability,
    map_vehicle_category_for_member3,
    normalize_passability_output,
    normalize_vision_output,
    normalize_voice_output,
)
from app.integrations.routing_adapter import (
    build_member4_suitability_dicts,
    load_authoritative_scenarios,
    normalize_handover_output,
    normalize_route_outcome,
    normalize_simulation_output,
    translate_suitability_value,
)
from app.main import create_app
from app.models.enums import (
    DataProvenance,
    HumanVerificationStatus,
    MediaKind,
    ProfileStatus,
    RoadCondition,
    RoutingOutcome,
    UserRole,
    VehicleCategory,
)
from app.repositories.routing import VillageRoutingBundle
from app.services.auth import AuthenticatedUser
from app.services.media import MediaService
from app.services.routing import RoutingService


def _fake_user(role: UserRole) -> AuthenticatedUser:
    return AuthenticatedUser(
        user_id=uuid.uuid4(),
        email="tester@example.com",
        display_name="Tester",
        role=role,
        status=ProfileStatus.ACTIVE,
        village_id=None,
        preferred_language="en",
        created_at=datetime.now(timezone.utc),
    )


def _fake_bundle(*, is_synthetic: bool) -> VillageRoutingBundle:
    return VillageRoutingBundle(
        village={
            "id": uuid.uuid4(),
            "village_code": "V-001",
            "name": "Demo Village",
            "provenance": "synthetic" if is_synthetic else "observed",
            "is_synthetic": is_synthetic,
        },
        nodes=[
            {
                "id": uuid.uuid4(),
                "node_code": "N-001",
                "name": "Entrance",
                "node_type": "entrance",
                "is_entry_point": True,
                "is_handover_candidate": False,
                "source_name": "synthetic",
                "provenance": "synthetic",
                "verification_status": "confirmed",
                "coordinates": [85.8185, 20.2922],
            },
            {
                "id": uuid.uuid4(),
                "node_code": "N-027",
                "name": "South Cluster",
                "node_type": "residential_access",
                "is_entry_point": False,
                "is_handover_candidate": False,
                "source_name": "synthetic",
                "provenance": "synthetic",
                "verification_status": "unverified",
                "coordinates": [85.8250, 20.2890],
            },
        ],
        segments=[],
        facilities=[],
        landmarks=[],
        residential_access=[],
        observations=[],
        node_uuid_by_code={},
        node_by_code={"N-001": {}, "N-027": {}},
        segment_codes={"R-001"},
        residential_node_codes=frozenset({"N-027"}),
        suitability_records=[],
    )


@pytest.mark.asyncio
async def test_media_reconciliation_ambiguous_does_not_delete_storage_object() -> None:
    storage = MagicMock()
    storage.is_configured = True
    storage.bucket = "road-reports"
    storage.upload_object = AsyncMock(return_value=None)
    storage.delete_object = AsyncMock(return_value=True)

    repo = MagicMock()
    repo.create_media_record = AsyncMock(side_effect=RuntimeError("Commit timed out"))
    repo.media_record_exists = AsyncMock(return_value=None)

    village_svc = MagicMock()
    village_svc.get_village_identity_or_404 = AsyncMock(
        return_value=SimpleNamespace(id=uuid.uuid4(), village_code="V-001")
    )

    upload = MagicMock()
    upload.content_type = "image/png"
    png_bytes = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
    buf = BytesIO(png_bytes)
    upload.read = AsyncMock(side_effect=lambda n: buf.read(n))

    service = MediaService(
        settings=Settings(_env_file=None, app_env="test"),
        storage_client=storage,
        village_service=village_svc,
        report_repo=repo,
    )
    fake_session = MagicMock()
    fake_session.__aenter__ = AsyncMock(return_value=MagicMock())
    fake_session.__aexit__ = AsyncMock(return_value=False)

    with pytest.raises(RuntimeError):
        await service.upload_temporary_media(
            user=_fake_user(UserRole.CITIZEN),
            village_code="V-001",
            media_type=MediaKind.IMAGE,
            upload=upload,
            session_factory=lambda: fake_session,  # type: ignore[arg-type]
        )

    storage.delete_object.assert_not_awaited()


def test_ai_and_passability_require_authentication_and_roles() -> None:
    app = create_app(Settings(_env_file=None, app_env="test"))
    with TestClient(app) as client:
        for path, body in (
            ("/api/v1/ai/vision", {"village_id": "V-001", "report_id": str(uuid.uuid4())}),
            ("/api/v1/ai/voice", {"village_id": "V-001", "report_id": str(uuid.uuid4())}),
            (
                "/api/v1/ai/passability",
                {"village_id": "V-001", "segment_id": "R-001", "vehicle": "ambulance"},
            ),
        ):
            resp = client.post(path, json=body)
            assert resp.status_code == 401


def test_ai_condition_passability_and_firetruck_normalization() -> None:
    assert map_intelligence_passability("suitable") == "passable"
    assert map_intelligence_passability("restricted") == "caution"
    assert map_intelligence_passability("unsuitable") == "impassable"
    assert map_intelligence_passability("unknown") == "unknown"

    cond, is_narrow = map_intelligence_condition("narrow_passage")
    assert cond == RoadCondition.OBSTRUCTION
    assert is_narrow is True

    mapped_strict, notes_strict = map_vehicle_category_for_member3(
        VehicleCategory.FIRE_TRUCK,
        available_vehicle_values={"ambulance", "car", "two_wheeler", "truck"},
        allow_provisional_truck=False,
    )
    assert mapped_strict is None
    assert "fire_truck" in notes_strict[0]

    mapped_demo, notes_demo = map_vehicle_category_for_member3(
        VehicleCategory.FIRE_TRUCK,
        available_vehicle_values={"ambulance", "car", "two_wheeler", "truck"},
        allow_provisional_truck=True,
    )
    assert mapped_demo == "truck"
    assert "Provisional" in notes_demo[0]

    raw_vision = SimpleNamespace(
        status="success",
        primary_condition="waterlogging",
        overall_severity="high",
        confidence=None,
        reasons=["Standing water visible across lane."],
        warnings=[],
        uncertainty=SimpleNamespace(summary="Depth unknown; human review required."),
        model_name="gemini-2.5-flash",
        errors=[],
    )
    vis, _db_vis = normalize_vision_output(raw_vision, analysis_id=uuid.uuid4())
    assert vis.provenance == "ai_inferred"
    assert vis.requires_human_verification is True
    assert vis.confidence is None
    assert vis.detected_condition == RoadCondition.WATERLOGGING

    raw_speech = SimpleNamespace(
        status="success",
        transcript="Mandir ke paas paani bhar gaya",
        detected_language="hi",
        confidence=None,
        is_incomplete_or_unclear=False,
        warnings=[],
        model_name="gemini-2.5-flash",
        errors=[],
    )
    raw_extract = SimpleNamespace(
        condition_labels=["waterlogging"],
        severity="high",
        landmarks=["Temple"],
        time_references=["today morning"],
        vehicle_restrictions=["ambulance cannot pass"],
        warnings=[],
        uncertain_interpretations=[],
        confidence=None,
    )
    voice, _db_voice = normalize_voice_output(
        speech_result=raw_speech,
        extraction_result=raw_extract,
        analysis_id=uuid.uuid4(),
        landmark_catalog=[
            {
                "landmark_code": "L-002",
                "name": "Village Temple",
                "local_aliases": ["Mandir", "Temple"],
                "hindi_aliases": [],
            }
        ],
    )
    assert voice.extracted_landmark_id == "L-002"
    assert voice.reported_vehicle_restriction == VehicleCategory.AMBULANCE
    assert voice.requires_human_verification is True

    pass_norm = normalize_passability_output(
        segment_code="R-027",
        vehicle=VehicleCategory.AMBULANCE,
        passability_result=SimpleNamespace(
            passability="restricted",
            source_type="system_derived",
            confidence=None,
            reasons=["High waterlogging severity"],
            missing_information=[],
            warnings=[],
        ),
        evidence_result=SimpleNamespace(freshness="fresh"),
        dominant_condition=RoadCondition.WATERLOGGING,
        evidence_references=["OBS-004"],
        latest_observed_at=None,
        highest_verification=HumanVerificationStatus.DISPUTED,
    )
    assert pass_norm.suitability == "caution"
    assert pass_norm.confidence is None


def test_suitability_and_routing_outcome_transformations() -> None:
    assert translate_suitability_value("passable") == "suitable"
    assert translate_suitability_value("caution") == "caution"
    assert translate_suitability_value("impassable") == "unsuitable"
    assert translate_suitability_value("unknown") == "unknown"

    adapted = build_member4_suitability_dicts(
        [
            {
                "segment_id": "R-027",
                "vehicle": "ambulance",
                "suitability": "impassable",
                "condition": "waterlogging",
            }
        ]
    )
    assert adapted[0]["passability"] == "unsuitable"
    assert "suitability" not in adapted[0]

    with pytest.raises(BadRequestError):
        normalize_route_outcome(
            village_code="V-001",
            vehicle=VehicleCategory.AMBULANCE,
            scenario_id=None,
            is_simulated=False,
            provenance=DataProvenance.SYNTHETIC,
            primary_raw={"status": "same_location", "origin_node_id": "N-001"},
        )

    insuff = normalize_route_outcome(
        village_code="V-001",
        vehicle=VehicleCategory.AMBULANCE,
        scenario_id=None,
        is_simulated=False,
        provenance=DataProvenance.SYNTHETIC,
        primary_raw={
            "status": "no_supported_route",
            "no_route_reason": "insufficient_evidence",
            "excluded_segments": [{"segment_id": "R-035"}],
            "explanation": "Missing evidence",
        },
    )
    assert insuff.status == RoutingOutcome.INSUFFICIENT_EVIDENCE
    assert insuff.reason_code == "insufficient_evidence"

    ho = normalize_route_outcome(
        village_code="V-001",
        vehicle=VehicleCategory.FIRE_TRUCK,
        scenario_id="SC-005",
        is_simulated=True,
        provenance=DataProvenance.SIMULATED,
        primary_raw={"status": "no_supported_route", "no_route_reason": "vehicle_unsuitable"},
        handover_raw={
            "status": "handover_candidate_available",
            "handover_candidate": {
                "node_id": "N-026",
                "coordinates": [85.8241, 20.2893],
                "vehicle_route": {"segment_ids": ["R-034"]},
                "remaining_network_distance_m": 175.0,
                "remaining_network_segment_ids": ["R-035"],
            },
            "explanation": "Reachable to N-026",
        },
    )
    assert ho.status == RoutingOutcome.HANDOVER_AVAILABLE
    assert ho.handover is not None and ho.handover.node_id == "N-026"


def test_residential_access_and_handover_redaction() -> None:
    non_synth = _fake_bundle(is_synthetic=False)
    with pytest.raises(UnauthenticatedError):
        RoutingService._enforce_residential_privacy(
            bundle=non_synth,
            involved_node_codes=["N-001", "N-027"],
            caller=None,
            had_auth_header=False,
        )
    with pytest.raises(ForbiddenError):
        RoutingService._enforce_residential_privacy(
            bundle=non_synth,
            involved_node_codes=["N-001", "N-027"],
            caller=_fake_user(UserRole.CITIZEN),
            had_auth_header=True,
        )
    assert RoutingService._enforce_residential_privacy(
        bundle=non_synth,
        involved_node_codes=["N-001", "N-027"],
        caller=_fake_user(UserRole.EMERGENCY_RESPONDER),
        had_auth_header=True,
    )

    ho_redacted = normalize_handover_output(
        {
            "status": "handover_candidate_available",
            "handover_candidate": {
                "node_id": "N-027",
                "coordinates": [85.8250, 20.2890],
                "vehicle_route": {"segment_ids": ["R-035"]},
                "remaining_network_distance_m": 50.0,
            },
        },
        village_code="V-001",
        primary_vehicle=VehicleCategory.AMBULANCE,
        is_simulated=False,
        provenance=DataProvenance.OBSERVED,
        redact_node_ids=frozenset({"N-027"}),
    )
    assert ho_redacted.found is False
    assert ho_redacted.node_id is None


def test_scenario_allowlist_and_simulation_isolation(tmp_path: Path) -> None:
    for fname, sc_id, stype in (
        ("normal.json", "SC-001", "normal"),
        ("heavy_rain.json", "SC-002", "heavy_rain"),
        ("localized_waterlogging.json", "SC-003", "waterlogging"),
        ("bridge_closure.json", "SC-004", "custom_closure"),
        ("restricted_final_lane.json", "SC-005", "custom_closure"),
    ):
        (tmp_path / fname).write_text(
            json.dumps(
                {
                    "scenario_id": sc_id,
                    "village_id": "V-001",
                    "name": fname,
                    "scenario_type": stype,
                    "parameters": {"rainfall_mm_hr": 50},
                    "affected_segments": [],
                }
            ),
            encoding="utf-8",
        )
    # Extra internal configs must never be included in scenario list
    (tmp_path / "simulation_config.json").write_text("{}", encoding="utf-8")
    (tmp_path / "infrastructure_config.json").write_text("{}", encoding="utf-8")

    defs = load_authoritative_scenarios(scenarios_dir=tmp_path, village_code="V-001")
    assert [d.metadata.scenario_id for d in defs] == [
        "SC-001",
        "SC-002",
        "SC-003",
        "SC-004",
        "SC-005",
    ]
    assert "rainfall_mm_hr" not in defs[1].metadata.parameters
    assert defs[1].metadata.parameters["synthetic_severity_index"] == 50.0

    sim_out = normalize_simulation_output(
        {
            "simulation_id": "SIM-001",
            "impact": {
                "affected_segment_ids": ["R-007"],
                "closed_segment_ids": ["R-007"],
                "isolated_clusters": [{"node_ids": ["N-027", "N-015"]}],
                "newly_inaccessible_facility_ids": ["F-007"],
            },
            "segment_states": {
                "R-007": {"temporary_state": "closed", "condition": "obstruction", "closed": True}
            },
            "accessibility_metrics": {"baseline_component_count": 1, "simulated_component_count": 2},
            "explanations": ["Bridge closed in simulation."],
        },
        village_code="V-001",
        scenario_id="SC-004",
        public_scenario_type="custom_closure",
        scenario_name="Canal Bridge Closure",
        vehicle=VehicleCategory.AMBULANCE,
        redact_node_ids=frozenset({"N-027"}),
    )
    assert sim_out.is_simulated is True
    assert sim_out.provenance == "simulated"
    assert sim_out.disconnected_node_ids == ["N-015"]


def test_missing_teammate_dependencies_raise_truthful_503() -> None:
    from app.integrations.intelligence_adapter import load_intelligence_bundle
    from app.integrations.routing_adapter import load_routing_bundle

    with pytest.raises(ServiceUnavailableError) as ai_exc:
        load_intelligence_bundle(Settings(_env_file=None, app_env="test"))
    assert ai_exc.value.status_code == 503

    with pytest.raises(ServiceUnavailableError) as rt_exc:
        load_routing_bundle()
    assert rt_exc.value.status_code == 503
