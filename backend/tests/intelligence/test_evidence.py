"""Unit tests for the GaonReach evidence intelligence module (Phase 6)."""

from datetime import datetime, timedelta, timezone

from app.intelligence.evidence import RuleBasedEvidenceEvaluator
from app.intelligence.schemas import (
    EvidenceAssessmentRequest,
    EvidenceFreshness,
    EvidenceItem,
    ProcessingStatus,
    RoadConditionLabel,
    SeverityLevel,
    SourceType,
    UncertaintyLevel,
)


def _now() -> datetime:
    return datetime(2026, 12, 30, 12, 0, tzinfo=timezone.utc)


def test_fresh_field_verified_evidence():
    now = _now()
    evaluator = RuleBasedEvidenceEvaluator()
    result = evaluator.evaluate(
        EvidenceAssessmentRequest(
            road_segment_id="seg-ev-01",
            reference_time=now,
            items=[
                EvidenceItem(
                    evidence_id="e1",
                    source_type=SourceType.FIELD_VERIFIED,
                    observed_at=now - timedelta(hours=1),
                    condition_labels=[RoadConditionLabel.NORMAL],
                    severity=SeverityLevel.NONE,
                )
            ],
        )
    )

    assert result.freshness == EvidenceFreshness.FRESH
    assert result.evidence_quality == "high"
    assert result.verification_status == "field_verified"
    assert result.is_verified is True
    assert result.confidence is None  # No unvalidated combined numerical score
    assert result.status == ProcessingStatus.SUCCESS


def test_old_stale_evidence():
    now = _now()
    evaluator = RuleBasedEvidenceEvaluator()
    result = evaluator.evaluate(
        EvidenceAssessmentRequest(
            road_segment_id="seg-ev-02",
            reference_time=now,
            items=[
                EvidenceItem(
                    evidence_id="e1",
                    source_type=SourceType.COMMUNITY_REPORTED,
                    observed_at=now - timedelta(hours=48),
                    condition_labels=[RoadConditionLabel.MUD],
                )
            ],
        )
    )

    assert result.freshness == EvidenceFreshness.STALE
    assert result.evidence_quality == "low"
    assert result.review_recommended is True
    assert result.status == ProcessingStatus.UNCERTAIN


def test_monsoon_mode_tightens_freshness():
    now = _now()
    evaluator = RuleBasedEvidenceEvaluator(monsoon_mode=True)
    result = evaluator.evaluate(
        EvidenceAssessmentRequest(
            road_segment_id="seg-ev-02b",
            reference_time=now,
            items=[
                EvidenceItem(
                    evidence_id="e1",
                    source_type=SourceType.COMMUNITY_REPORTED,
                    observed_at=now - timedelta(hours=8),
                    condition_labels=[RoadConditionLabel.WATERLOGGING],
                )
            ],
        )
    )
    assert result.freshness == EvidenceFreshness.STALE


def test_missing_timestamp_stays_unknown():
    now = _now()
    evaluator = RuleBasedEvidenceEvaluator()
    result = evaluator.evaluate(
        EvidenceAssessmentRequest(
            road_segment_id="seg-ev-03",
            reference_time=now,
            items=[
                EvidenceItem(
                    evidence_id="e1",
                    source_type=SourceType.COMMUNITY_REPORTED,
                    observed_at=None,
                    condition_labels=[RoadConditionLabel.POTHOLE],
                )
            ],
        )
    )

    assert result.freshness == EvidenceFreshness.UNKNOWN
    assert result.evidence_quality == "unknown"
    assert any("missing observed_at" in m for m in result.missing_information)


def test_conflicting_reports_are_preserved_and_flagged():
    now = _now()
    evaluator = RuleBasedEvidenceEvaluator()
    result = evaluator.evaluate(
        EvidenceAssessmentRequest(
            road_segment_id="seg-ev-04",
            reference_time=now,
            items=[
                EvidenceItem(
                    evidence_id="e1",
                    source_type=SourceType.COMMUNITY_REPORTED,
                    observed_at=now - timedelta(hours=1),
                    condition_labels=[RoadConditionLabel.NORMAL],
                    severity=SeverityLevel.NONE,
                ),
                EvidenceItem(
                    evidence_id="e2",
                    source_type=SourceType.COMMUNITY_REPORTED,
                    observed_at=now - timedelta(minutes=30),
                    condition_labels=[RoadConditionLabel.WATERLOGGING],
                    severity=SeverityLevel.HIGH,
                ),
                EvidenceItem(
                    evidence_id="e3",
                    source_type=SourceType.AI_INFERRED,
                    observed_at=now - timedelta(minutes=20),
                    condition_labels=[RoadConditionLabel.MUD],
                    severity=SeverityLevel.MODERATE,
                ),
            ],
        )
    )

    assert result.has_conflict is True
    assert len(result.conflict_details) >= 2
    assert result.evidence_quality == "low"
    assert result.review_recommended is True
    assert result.independent_source_count == 3  # Originals preserved


def test_duplicate_reports_are_not_counted_as_independent():
    now = _now()
    evaluator = RuleBasedEvidenceEvaluator()
    result = evaluator.evaluate(
        EvidenceAssessmentRequest(
            road_segment_id="seg-ev-05",
            reference_time=now,
            items=[
                EvidenceItem(
                    evidence_id="e1",
                    report_id="rpt-dup",
                    source_type=SourceType.COMMUNITY_REPORTED,
                    observed_at=now - timedelta(hours=1),
                    condition_labels=[RoadConditionLabel.WATERLOGGING],
                    content_fingerprint="abc123",
                ),
                EvidenceItem(
                    evidence_id="e2",
                    report_id="rpt-dup",
                    source_type=SourceType.COMMUNITY_REPORTED,
                    observed_at=now - timedelta(hours=1),
                    condition_labels=[RoadConditionLabel.WATERLOGGING],
                    content_fingerprint="abc123",
                ),
            ],
        )
    )

    assert result.has_possible_duplicates is True
    assert result.duplicate_count == 1
    assert result.duplicate_evidence_ids == ["e2"]
    assert result.independent_source_count == 1
    assert result.community_report_count == 2  # Original count preserved


def test_ai_prediction_never_counts_as_field_verification():
    now = _now()
    evaluator = RuleBasedEvidenceEvaluator()
    result = evaluator.evaluate(
        EvidenceAssessmentRequest(
            road_segment_id="seg-ev-06",
            reference_time=now,
            items=[
                EvidenceItem(
                    evidence_id="e1",
                    source_type=SourceType.AI_INFERRED,
                    observed_at=now - timedelta(minutes=15),
                    condition_labels=[RoadConditionLabel.NORMAL],
                    confidence=0.95,
                )
            ],
        )
    )

    assert result.ai_inferred_count == 1
    assert result.field_verified_count == 0
    assert result.is_verified is False
    assert result.verification_status == "unverified"
    assert result.evidence_quality == "low"
    assert result.review_recommended is True


def test_admin_reviewed_kept_separate_from_field_verified():
    now = _now()
    evaluator = RuleBasedEvidenceEvaluator()
    result = evaluator.evaluate(
        EvidenceAssessmentRequest(
            road_segment_id="seg-ev-06b",
            reference_time=now,
            items=[
                EvidenceItem(
                    evidence_id="e1",
                    source_type=SourceType.ADMIN_REVIEWED,
                    observed_at=now - timedelta(hours=2),
                    condition_labels=[RoadConditionLabel.POTHOLE],
                )
            ],
        )
    )

    assert result.admin_reviewed_count == 1
    assert result.field_verified_count == 0
    assert result.verification_status == "admin_reviewed"
    assert result.is_verified is False


def test_incomplete_and_invalid_evidence_records():
    now = _now()
    evaluator = RuleBasedEvidenceEvaluator()

    incomplete = evaluator.evaluate(
        EvidenceAssessmentRequest(
            road_segment_id="seg-ev-07",
            reference_time=now,
            items=[
                EvidenceItem(
                    evidence_id="e1",
                    source_type=SourceType.COMMUNITY_REPORTED,
                    observed_at=now - timedelta(hours=1),
                    condition_labels=[],
                )
            ],
        )
    )
    assert incomplete.evidence_quality == "low"
    assert any("no condition_labels" in m for m in incomplete.missing_information)

    invalid_all = evaluator.evaluate(
        EvidenceAssessmentRequest(
            road_segment_id="seg-ev-08",
            reference_time=now,
            items=[
                EvidenceItem(
                    evidence_id="   ",
                    source_type=SourceType.COMMUNITY_REPORTED,
                    observed_at=now,
                )
            ],
        )
    )
    assert invalid_all.status == ProcessingStatus.FAILED
    assert invalid_all.errors[0].code == "invalid_evidence_records"
    assert invalid_all.uncertainty.level == UncertaintyLevel.HIGH
