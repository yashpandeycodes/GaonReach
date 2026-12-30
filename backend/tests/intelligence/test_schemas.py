"""Unit tests for shared Pydantic schemas and module interfaces."""

from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from app.intelligence.interfaces import (
    EvidenceEvaluator,
    IntelligenceModuleError,
    ModuleNotImplementedError,
    PassabilityAssessor,
    ReportExtractor,
    SpeechTranscriber,
    VisionAnalyzer,
)
from app.intelligence.schemas import (
    CombinedIntelligenceResult,
    DetectedCondition,
    EvidenceAssessmentRequest,
    EvidenceAssessmentResult,
    EvidenceFreshness,
    EvidenceItem,
    GeoLocation,
    ImageAnalysisRequest,
    ImageAnalysisResult,
    LanguageCode,
    PassabilityStatus,
    ProcessingStatus,
    ReportExtractionRequest,
    ReportExtractionResult,
    RoadConditionLabel,
    SeverityLevel,
    SourceType,
    SpeechTranscriptionRequest,
    SpeechTranscriptionResult,
    VehiclePassabilityRequest,
    VehiclePassabilityResult,
    VehicleType,
)


def test_image_analysis_request_and_result():
    req = ImageAnalysisRequest(report_id="rpt-001", image_path="datasets/ai/images/road1.jpg")
    assert req.location is None
    assert req.source_type == SourceType.COMMUNITY_REPORTED

    result = ImageAnalysisResult(
        report_id=req.report_id,
        status=ProcessingStatus.UNCERTAIN,
        conditions=[
            DetectedCondition(
                label=RoadConditionLabel.WATERLOGGING,
                confidence=0.72,
                severity=SeverityLevel.MODERATE,
            )
        ],
        primary_condition=RoadConditionLabel.WATERLOGGING,
        overall_severity=SeverityLevel.MODERATE,
        confidence=0.72,
    )
    assert result.source_type == SourceType.AI_INFERRED
    assert result.uncertainty.requires_human_review is True


def test_confidence_bounds_are_enforced():
    with pytest.raises(ValidationError):
        DetectedCondition(label=RoadConditionLabel.POTHOLE, confidence=1.5)

    with pytest.raises(ValidationError):
        DetectedCondition(label=RoadConditionLabel.POTHOLE, confidence=-0.1)


def test_geolocation_bounds_are_enforced():
    valid = GeoLocation(latitude=26.8467, longitude=80.9462, accuracy_meters=12.0)
    assert valid.latitude == 26.8467

    with pytest.raises(ValidationError):
        GeoLocation(latitude=95.0, longitude=80.0)

    with pytest.raises(ValidationError):
        GeoLocation(latitude=26.0, longitude=190.0)


def test_speech_transcription_schema():
    req = SpeechTranscriptionRequest(report_id="rpt-002", language_hint=LanguageCode.HI)
    res = SpeechTranscriptionResult(
        report_id=req.report_id,
        status=ProcessingStatus.PARTIAL,
        transcript="school ke paas paani bhara hai",
        detected_language=LanguageCode.HI,
        confidence=0.65,
        is_incomplete_or_unclear=True,
    )
    assert res.source_type == SourceType.AI_INFERRED
    assert res.is_incomplete_or_unclear is True


def test_report_extraction_separates_facts_and_does_not_invent_location():
    req = ReportExtractionRequest(
        report_id="rpt-003",
        text="Heavy waterlogging near primary school since morning.",
        language=LanguageCode.EN,
    )
    res = ReportExtractionResult(
        report_id=req.report_id,
        status=ProcessingStatus.SUCCESS,
        condition_labels=[RoadConditionLabel.WATERLOGGING],
        severity=SeverityLevel.UNKNOWN,
        landmarks=["primary school"],
        time_references=["since morning"],
        extracted_facts=["Report mentions waterlogging near primary school."],
        uncertain_interpretations=["Actual water depth cannot be determined from text alone."],
    )
    assert res.location is None
    assert len(res.extracted_facts) == 1
    assert len(res.uncertain_interpretations) == 1


def test_vehicle_passability_defaults_to_unknown_with_warning():
    req = VehiclePassabilityRequest(
        road_segment_id="seg-101",
        vehicle_type=VehicleType.AMBULANCE,
        observed_conditions=[RoadConditionLabel.WATERLOGGING],
    )
    res = VehiclePassabilityResult(
        road_segment_id=req.road_segment_id,
        vehicle_type=req.vehicle_type,
        status=ProcessingStatus.UNCERTAIN,
    )
    assert res.passability == PassabilityStatus.UNKNOWN
    assert any("does not guarantee safe passage" in w for w in res.warnings)


def test_evidence_assessment_tracks_sources_separately():
    now = datetime.now(timezone.utc)
    req = EvidenceAssessmentRequest(
        road_segment_id="seg-101",
        reference_time=now,
        items=[
            EvidenceItem(evidence_id="e1", source_type=SourceType.COMMUNITY_REPORTED, observed_at=now),
            EvidenceItem(evidence_id="e2", source_type=SourceType.AI_INFERRED, observed_at=now),
            EvidenceItem(evidence_id="e3", source_type=SourceType.FIELD_VERIFIED, observed_at=now),
        ],
    )
    res = EvidenceAssessmentResult(
        road_segment_id=req.road_segment_id,
        status=ProcessingStatus.SUCCESS,
        freshness=EvidenceFreshness.FRESH,
        community_report_count=1,
        ai_inferred_count=1,
        field_verified_count=1,
        independent_source_count=3,
    )
    assert res.community_report_count == 1
    assert res.ai_inferred_count == 1
    assert res.field_verified_count == 1


def test_combined_intelligence_result():
    combined = CombinedIntelligenceResult(
        report_id="rpt-004",
        road_segment_id="seg-202",
        status=ProcessingStatus.NOT_IMPLEMENTED,
        warnings=["Placeholder result only."],
    )
    assert combined.location is None
    assert combined.source_type == SourceType.SYSTEM_DERIVED
    assert combined.uncertainty.requires_human_review is True


def test_abstract_interfaces_cannot_be_instantiated_directly():
    # Typed as type[object] because this test intentionally tries to
    # instantiate abstract classes to confirm Python raises TypeError.
    abstract_classes: tuple[type[object], ...] = (
        VisionAnalyzer,
        SpeechTranscriber,
        ReportExtractor,
        PassabilityAssessor,
        EvidenceEvaluator,
    )
    for cls in abstract_classes:
        with pytest.raises(TypeError):
            cls()


def test_custom_exception_attributes():
    err = ModuleNotImplementedError("vision")
    assert isinstance(err, IntelligenceModuleError)
    assert err.module == "vision"
    assert err.code == "not_implemented"
