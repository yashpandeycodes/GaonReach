"""Tests for handover.py, accessibility_analysis.py, and Phase 5 integration."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from app.routing.accessibility_analysis import AccessibilityStatus
from app.routing.interfaces import GeoJSONPoint, RouteCalculationRequest
from app.routing.routing_engine import RoutingEngine
from app.routing.routing_policy import RoutingPolicy
from app.routing.suitability_adapter import MockSuitabilityProvider

DEMO_REF_TIME = datetime.fromisoformat("2026-12-30T10:00:00+05:30")


def test_direct_route_requires_no_handover() -> None:
    engine = RoutingEngine.from_dataset()
    mock_assessments = MockSuitabilityProvider.from_file().get_assessments()

    res = engine.find_handover_point(
        "N-001",
        "N-011",
        vehicle="ambulance",
        assessments=mock_assessments,
        reference_time=DEMO_REF_TIME,
    )
    assert res["status"] == "direct_route_available"
    assert res["direct_access"] is True
    assert res["handover_required"] is False


def test_emergency_handover_n027_and_ranking() -> None:
    engine = RoutingEngine.from_dataset()
    mock_assessments = MockSuitabilityProvider.from_file().get_assessments()

    acc = engine.analyse_accessibility(
        "N-001",
        "N-027",
        vehicle="ambulance",
        assessments=mock_assessments,
        reference_time=DEMO_REF_TIME,
    )
    assert acc["accessibility_status"] == AccessibilityStatus.VEHICLE_RESTRICTED.value
    assert acc["handover_status"] == "handover_candidate_available"
    hp = acc["handover"]["handover_candidate"]
    assert hp["candidate_id"] == "HP-001"
    assert hp["node_id"] == "N-026"
    assert acc["handover"]["remaining_network_distance_m"] == 174.94
    assert acc["handover"]["remaining_access_verified"] is False
    assert acc["handover"]["requires_human_confirmation"] is True
    json.dumps(acc)


def test_bridge_disconnection_no_invented_handover_path() -> None:
    engine = RoutingEngine.from_dataset()
    mock_assessments = MockSuitabilityProvider.from_file().get_assessments()

    acc = engine.analyse_accessibility(
        "N-001",
        "N-030",
        vehicle="ambulance",
        assessments=mock_assessments,
        excluded_segment_ids=["R-007"],
        reference_time=DEMO_REF_TIME,
    )
    assert acc["accessibility_status"] == AccessibilityStatus.DESTINATION_DISCONNECTED.value
    assert acc["handover_status"] == "no_eligible_handover"
    assert acc["handover"]["remaining_network_distance_m"] is None


def test_insufficient_evidence_unverified_handover() -> None:
    engine = RoutingEngine.from_dataset()
    mock_assessments = MockSuitabilityProvider.from_file().get_assessments()
    unverified_fixture = [
        {
            "candidate_id": "HP-UNV",
            "node_id": "N-013",
            "name": "Water Tank Junction",
            "verification_state": "unverified",
            "is_simulated": True,
            "supported_vehicles": ["ambulance"],
        }
    ]
    acc = engine.analyse_accessibility(
        "N-001",
        "N-014",
        vehicle="ambulance",
        policy=RoutingPolicy.EVIDENCE_STRICT,
        assessments=mock_assessments,
        handover_candidates=unverified_fixture,
        reference_time=DEMO_REF_TIME,
    )
    assert acc["accessibility_status"] == AccessibilityStatus.INSUFFICIENT_EVIDENCE.value
    assert acc["handover_status"] == "no_eligible_handover"
    assert len(acc["handover"]["unverified_candidates_requiring_confirmation"]) == 1


def test_protocol_alternatives_and_export_file() -> None:
    engine = RoutingEngine.from_dataset()
    req = RouteCalculationRequest(
        origin=GeoJSONPoint(coordinates=(85.8185, 20.2922)),
        destination=GeoJSONPoint(coordinates=(85.8244, 20.2966)),
        vehicle="ambulance",
        max_alternatives=3,
    )
    alts = engine.calculate_alternative_routes(req)
    assert len(alts) == 3
    assert alts[0].rank == 1

    export_path = (
        Path(__file__).resolve().parents[3]
        / "datasets"
        / "gis"
        / "processed"
        / "phase5"
        / "phase5_accessibility_export.json"
    )
    assert export_path.is_file()
