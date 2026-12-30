"""Unit tests for the explainable vehicle-specific passability engine (Phase 5)."""

import pytest
from pydantic import ValidationError

from app.intelligence.passability import (
    RuleBasedPassabilityAssessor,
    VehicleProfile,
    export_segment_suitability,
)
from app.intelligence.schemas import (
    EvidenceFreshness,
    PassabilityStatus,
    ProcessingStatus,
    RoadConditionLabel,
    SeverityLevel,
    SourceType,
    UncertaintyLevel,
    VehiclePassabilityRequest,
    VehicleType,
)


def test_known_suitable_verified_normal_segment():
    assessor = RuleBasedPassabilityAssessor()
    result = assessor.assess(
        VehiclePassabilityRequest(
            road_segment_id="seg-01",
            vehicle_type=VehicleType.AMBULANCE,
            observed_conditions=[RoadConditionLabel.NORMAL],
            road_surface="paved",
            road_width_meters=4.2,
            evidence_freshness=EvidenceFreshness.FRESH,
            evidence_confidence=0.92,
            evidence_sources=[SourceType.FIELD_VERIFIED, SourceType.COMMUNITY_REPORTED],
            has_field_verification=True,
            report_age_hours=2.0,
        )
    )

    assert result.passability == PassabilityStatus.SUITABLE
    assert result.status == ProcessingStatus.SUCCESS
    assert result.source_type == SourceType.SYSTEM_DERIVED
    assert any("does not guarantee safe passage" in w for w in result.warnings)
    assert any("Field verification" in e for e in result.evidence_used)


def test_waterlogged_segment_with_and_without_depth():
    assessor = RuleBasedPassabilityAssessor()

    deep = assessor.assess(
        VehiclePassabilityRequest(
            road_segment_id="seg-02",
            vehicle_type=VehicleType.CAR,
            observed_conditions=[RoadConditionLabel.WATERLOGGING],
            road_width_meters=4.0,
            water_depth_cm=35.0,
            evidence_freshness=EvidenceFreshness.FRESH,
        )
    )
    assert deep.passability == PassabilityStatus.UNSUITABLE
    assert any("Water depth" in r for r in deep.reasons)

    unknown_depth = assessor.assess(
        VehiclePassabilityRequest(
            road_segment_id="seg-02b",
            vehicle_type=VehicleType.AMBULANCE,
            observed_conditions=[RoadConditionLabel.WATERLOGGING],
            road_width_meters=4.0,
            severity=SeverityLevel.MODERATE,
            evidence_freshness=EvidenceFreshness.FRESH,
        )
    )
    assert unknown_depth.passability == PassabilityStatus.RESTRICTED
    assert any("Water depth is unknown" in m for m in unknown_depth.missing_information)


def test_muddy_segment_varies_by_vehicle_profile():
    assessor = RuleBasedPassabilityAssessor()

    bike = assessor.assess(
        VehiclePassabilityRequest(
            road_segment_id="seg-03",
            vehicle_type=VehicleType.TWO_WHEELER,
            observed_conditions=[RoadConditionLabel.MUD],
            severity=SeverityLevel.HIGH,
            evidence_freshness=EvidenceFreshness.FRESH,
        )
    )
    tractor = assessor.assess(
        VehiclePassabilityRequest(
            road_segment_id="seg-03",
            vehicle_type=VehicleType.TRACTOR,
            observed_conditions=[RoadConditionLabel.MUD],
            road_width_meters=4.0,
            severity=SeverityLevel.HIGH,
            evidence_freshness=EvidenceFreshness.FRESH,
        )
    )
    assert bike.passability == PassabilityStatus.UNSUITABLE
    assert tractor.passability == PassabilityStatus.RESTRICTED


def test_obstructed_segment_is_unsuitable():
    assessor = RuleBasedPassabilityAssessor()
    result = assessor.assess(
        VehiclePassabilityRequest(
            road_segment_id="seg-04",
            vehicle_type=VehicleType.AMBULANCE,
            observed_conditions=[RoadConditionLabel.OBSTRUCTION],
            severity=SeverityLevel.HIGH,
            has_obstruction=True,
            road_width_meters=4.5,
        )
    )
    assert result.passability == PassabilityStatus.UNSUITABLE
    assert any("obstruction" in r.lower() for r in result.reasons)


def test_missing_width_never_becomes_suitable_for_ambulance():
    assessor = RuleBasedPassabilityAssessor()
    result = assessor.assess(
        VehiclePassabilityRequest(
            road_segment_id="seg-05",
            vehicle_type=VehicleType.AMBULANCE,
            observed_conditions=[RoadConditionLabel.NORMAL],
            road_width_meters=None,
            evidence_freshness=EvidenceFreshness.FRESH,
            evidence_confidence=0.95,
            has_field_verification=True,
        )
    )
    assert result.passability == PassabilityStatus.UNKNOWN
    assert result.status == ProcessingStatus.UNCERTAIN
    assert any("Road width is unknown" in m for m in result.missing_information)


def test_conflicting_evidence_prevents_suitable():
    assessor = RuleBasedPassabilityAssessor()
    result = assessor.assess(
        VehiclePassabilityRequest(
            road_segment_id="seg-06",
            vehicle_type=VehicleType.CAR,
            observed_conditions=[RoadConditionLabel.NORMAL],
            road_width_meters=4.0,
            evidence_freshness=EvidenceFreshness.FRESH,
            evidence_confidence=0.9,
            has_conflicting_evidence=True,
        )
    )
    assert result.passability == PassabilityStatus.UNKNOWN
    assert any("Conflicting evidence" in r for r in result.reasons)


def test_stale_evidence_prevents_suitable():
    assessor = RuleBasedPassabilityAssessor()
    result = assessor.assess(
        VehiclePassabilityRequest(
            road_segment_id="seg-07",
            vehicle_type=VehicleType.CAR,
            observed_conditions=[RoadConditionLabel.NORMAL],
            road_width_meters=4.0,
            evidence_freshness=EvidenceFreshness.STALE,
            report_age_hours=72.0,
            has_field_verification=True,
        )
    )
    assert result.passability == PassabilityStatus.UNKNOWN
    assert any("stale" in r.lower() for r in result.reasons)


def test_custom_configurable_vehicle_profile():
    custom_profiles = {
        VehicleType.AMBULANCE: VehicleProfile(
            vehicle_type=VehicleType.AMBULANCE,
            label="Large ICU Ambulance",
            min_width_meters=4.0,
            max_water_depth_cm=15.0,
            requires_known_width_for_suitable=True,
        )
    }
    assessor = RuleBasedPassabilityAssessor(profiles=custom_profiles)
    result = assessor.assess(
        VehiclePassabilityRequest(
            road_segment_id="seg-08",
            vehicle_type=VehicleType.AMBULANCE,
            observed_conditions=[RoadConditionLabel.NORMAL],
            road_width_meters=3.5,
            evidence_freshness=EvidenceFreshness.FRESH,
            has_field_verification=True,
        )
    )
    assert result.passability == PassabilityStatus.UNSUITABLE
    assert result.profile_name == "Large ICU Ambulance"


def test_invalid_input_is_handled_cleanly():
    assessor = RuleBasedPassabilityAssessor()
    bad_id = assessor.assess(
        VehiclePassabilityRequest(road_segment_id="   ", vehicle_type=VehicleType.CAR)
    )
    assert bad_id.status == ProcessingStatus.FAILED
    assert bad_id.passability == PassabilityStatus.UNKNOWN

    with pytest.raises(ValidationError):
        VehiclePassabilityRequest(
            road_segment_id="seg-bad",
            vehicle_type=VehicleType.CAR,
            road_width_meters=-2.0,
        )


def test_unknown_or_uncertain_never_becomes_suitable():
    assessor = RuleBasedPassabilityAssessor()
    empty = assessor.assess(
        VehiclePassabilityRequest(
            road_segment_id="seg-09",
            vehicle_type=VehicleType.TWO_WHEELER,
            observed_conditions=[],
            evidence_freshness=EvidenceFreshness.FRESH,
        )
    )
    assert empty.passability == PassabilityStatus.UNKNOWN
    assert empty.uncertainty.level == UncertaintyLevel.HIGH

    uncertain = assessor.assess(
        VehiclePassabilityRequest(
            road_segment_id="seg-10",
            vehicle_type=VehicleType.TWO_WHEELER,
            observed_conditions=[RoadConditionLabel.UNCERTAIN],
            evidence_freshness=EvidenceFreshness.FRESH,
            evidence_confidence=0.95,
        )
    )
    assert uncertain.passability == PassabilityStatus.UNKNOWN


def test_export_segment_suitability_for_member4():
    assessor = RuleBasedPassabilityAssessor()
    res = assessor.assess(
        VehiclePassabilityRequest(
            road_segment_id="seg-42",
            vehicle_type=VehicleType.AMBULANCE,
            observed_conditions=[RoadConditionLabel.WATERLOGGING],
            road_width_meters=3.8,
        )
    )
    exported = export_segment_suitability(res)
    assert exported["road_segment_id"] == "seg-42"
    assert exported["vehicle_type"] == "ambulance"
    assert exported["passability"] == "restricted"
    assert "reasons" in exported and "warnings" in exported and "assessed_at" in exported
