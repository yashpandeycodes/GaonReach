"""Tests for suitability_adapter.py and MockSuitabilityProvider."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from app.routing.constants import RoadCondition, VehicleCategory
from app.routing.exceptions import InvalidVehicleError, RoutingError
from app.routing.interfaces import VehicleSuitabilityAssessment
from app.routing.suitability_adapter import (
    MockSuitabilityProvider,
    normalize_suitability_assessments,
)


def test_normalize_phase0_model_and_dict_payloads() -> None:
    ref_time = datetime(2026, 12, 30, 10, 0, tzinfo=timezone.utc)
    m3_model = VehicleSuitabilityAssessment(
        segment_id="R-001",
        vehicle=VehicleCategory.AMBULANCE,
        passability="impassable",
        condition=RoadCondition.OBSTRUCTION,
        confidence=0.95,
        restriction_codes=["fallen_tree"],
        explanation="Tree blocking carriageway",
        evidence_timestamp=datetime(2026, 12, 30, 9, 0, tzinfo=timezone.utc),
        freshness_status="fresh",
    )
    dict_payload = {
        "segment_id": "R-011",
        "vehicle": "ambulance",
        "status": "unsuitable",
        "confidence": None,
        "reasons": ["Below clearance"],
        "evidence_status": "simulated_verified",
        "observed_at": "2026-12-30T08:30:00Z",
        "source": "synthetic",
        "requires_verification": True,
    }
    res = normalize_suitability_assessments(
        [m3_model, dict_payload],
        vehicle=VehicleCategory.AMBULANCE,
        reference_time=ref_time,
    )
    # High confidence on an obstruction must remain unsuitable (confidence != suitability)
    assert res["R-001"].status == "unsuitable"
    assert res["R-001"].confidence == 0.95
    assert res["R-011"].status == "unsuitable"
    assert res["R-011"].confidence is None


def test_conflicting_and_stale_detection() -> None:
    ref_time = datetime(2026, 12, 30, 10, 0, tzinfo=timezone.utc)
    assessments = [
        {
            "segment_id": "R-027",
            "vehicle": "ambulance",
            "status": "suitable",
            "observed_at": "2026-12-29T10:00:00Z",
        },
        {
            "segment_id": "R-027",
            "vehicle": "ambulance",
            "status": "caution",
            "observed_at": "2026-12-30T08:00:00Z",
        },
        {
            "segment_id": "R-016",
            "vehicle": "ambulance",
            "status": "unknown",
            "observed_at": "2026-11-01T10:00:00Z",
        },
    ]
    res = normalize_suitability_assessments(
        assessments, vehicle=VehicleCategory.AMBULANCE, reference_time=ref_time
    )
    assert res["R-027"].has_conflict is True
    assert res["R-027"].status == "caution"
    assert res["R-016"].freshness_status == "stale"


def test_invalid_payloads_and_mock_provider() -> None:
    with pytest.raises(RoutingError):
        normalize_suitability_assessments(
            [{"segment_id": "R-001", "vehicle": "car", "status": "flyable"}],
            vehicle=VehicleCategory.CAR,
        )
    with pytest.raises(InvalidVehicleError):
        normalize_suitability_assessments(
            [{"segment_id": "R-001", "vehicle": "tank", "status": "suitable"}],
            vehicle=VehicleCategory.CAR,
        )
    mock = MockSuitabilityProvider.from_file()
    assert mock.is_mock is True
    assert len(mock.get_assessments("ambulance")) >= 5
