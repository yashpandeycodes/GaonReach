"""Tests for vehicle_routing.py, route_comparison.py, and explanations."""

from __future__ import annotations

import json
import math
from datetime import datetime

from app.routing.constants import VehicleCategory
from app.routing.interfaces import GeoJSONPoint, RouteCalculationRequest
from app.routing.routing_engine import RoutingEngine
from app.routing.routing_policy import RoutingPolicy
from app.routing.suitability_adapter import MockSuitabilityProvider

DEMO_REF_TIME = datetime.fromisoformat("2026-12-30T10:00:00+05:30")


def test_four_vehicle_comparison_and_dijkstra_astar_equivalence() -> None:
    engine = RoutingEngine.from_dataset()
    mock_assessments = MockSuitabilityProvider.from_file().get_assessments()

    rows = engine.compare_vehicles(
        "N-001",
        "N-011",
        assessments=mock_assessments,
        reference_time=DEMO_REF_TIME,
    )
    by_veh = {r["vehicle"]: r for r in rows}

    assert by_veh["two_wheeler"]["status"] == "route_found"
    assert by_veh["two_wheeler"]["total_distance_m"] == 969.42
    assert "R-011" in by_veh["two_wheeler"]["segment_ids"]

    for heavy in ("car", "ambulance", "fire_truck"):
        assert by_veh[heavy]["status"] == "route_found"
        assert by_veh[heavy]["total_distance_m"] == 1269.20
        assert "R-011" not in by_veh[heavy]["segment_ids"]
        assert "R-011" in by_veh[heavy]["explanation"]

    # Dijkstra vs A* equivalence across all 4 vehicles
    for veh in VehicleCategory:
        r_d = engine.vehicle_route(
            "N-001", "N-011", vehicle=veh, assessments=mock_assessments, algorithm="dijkstra", reference_time=DEMO_REF_TIME
        )
        r_a = engine.vehicle_route(
            "N-001", "N-011", vehicle=veh, assessments=mock_assessments, algorithm="astar", reference_time=DEMO_REF_TIME
        )
        assert r_d["status"] == r_a["status"] == "route_found"
        assert math.isclose(r_d["routing_cost"], r_a["routing_cost"], abs_tol=0.02)
        assert math.isclose(r_d["total_distance_m"], r_a["total_distance_m"], abs_tol=0.02)


def test_route_comparison_and_condition_penalty_detour() -> None:
    engine = RoutingEngine.from_dataset()
    comp = engine.compare_routes("N-001", "N-011", vehicle="ambulance")
    assert comp["distance_difference_m"] == 299.78
    assert comp["distance_increase_percent"] == 30.92
    assert comp["avoided_segments"][0]["segment_id"] == "R-011"
    assert comp["avoided_segments"][0]["reason"] == "INSUFFICIENT_WIDTH"

    # Condition penalty vs closure on R-027 for two_wheeler
    caution_res = engine.vehicle_route(
        "N-001",
        "N-022",
        vehicle="two_wheeler",
        assessments=[
            {"segment_id": "R-027", "vehicle": "two_wheeler", "status": "caution", "condition": "waterlogging"},
            {"segment_id": "R-028", "vehicle": "two_wheeler", "status": "suitable", "condition": "normal"},
        ],
    )
    assert caution_res["status"] == "route_found"
    assert caution_res["total_distance_m"] == 1045.26
    assert "R-027" not in caution_res["segment_ids"]


def test_vehicle_specific_disconnection_and_strict_evidence() -> None:
    engine = RoutingEngine.from_dataset()
    mock_assessments = MockSuitabilityProvider.from_file().get_assessments()

    # Demo C: two_wheeler reaches N-027, ambulance gets no_supported_route
    r_tw = engine.vehicle_route(
        "N-001", "N-027", vehicle="two_wheeler", assessments=mock_assessments, reference_time=DEMO_REF_TIME
    )
    r_amb = engine.vehicle_route(
        "N-001", "N-027", vehicle="ambulance", assessments=mock_assessments, reference_time=DEMO_REF_TIME
    )
    assert r_tw["status"] == "route_found"
    assert r_amb["status"] == "no_supported_route"
    assert r_amb["no_route_reason"] == "vehicle_unsuitable"
    assert r_amb["geometry"] is None
    assert "R-035" in r_amb["explanation"]

    # Demo D: evidence_strict rejects stale/unknown R-016 to N-014
    r_strict = engine.vehicle_route(
        "N-001",
        "N-014",
        vehicle="ambulance",
        policy=RoutingPolicy.EVIDENCE_STRICT,
        assessments=mock_assessments,
        reference_time=DEMO_REF_TIME,
    )
    assert r_strict["status"] == "no_supported_route"
    assert r_strict["no_route_reason"] == "insufficient_evidence"


def test_protocol_coordinate_routing_and_json_serializable() -> None:
    engine = RoutingEngine.from_dataset()
    req = RouteCalculationRequest(
        origin=GeoJSONPoint(coordinates=(85.8185, 20.2922)),
        destination=GeoJSONPoint(coordinates=(85.8244, 20.2966)),
        vehicle=VehicleCategory.AMBULANCE,
    )
    resp = engine.calculate_vehicle_route(req)
    assert resp.status == "route_found"
    assert resp.total_distance_m == 1269.20
    assert "R-011" not in resp.segment_ids
    json.dumps(resp.model_dump(mode="json"))

    # Baseline graph remains unchanged
    assert engine.road_graph.node_count == 34
    assert engine.road_graph.physical_segment_count == 48
