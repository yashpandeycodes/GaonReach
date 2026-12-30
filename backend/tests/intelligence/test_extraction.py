"""Unit tests for GaonReach road report information extraction (Phase 4)."""

from app.intelligence.extraction import (
    RuleBasedReportExtractor,
    extract_from_transcription,
)
from app.intelligence.schemas import (
    LanguageCode,
    ProcessingStatus,
    ReportExtractionRequest,
    RoadConditionLabel,
    SeverityLevel,
    SourceType,
    SpeechTranscriptionResult,
    UncertaintyLevel,
)


def test_clear_hindi_report_extraction():
    text = "स्कूल के पास पानी भरा है और बाइक निकलने में दिक्कत हो रही है।"
    extractor = RuleBasedReportExtractor()
    result = extractor.extract(
        ReportExtractionRequest(
            report_id="ex-001",
            text=text,
            language=LanguageCode.HI,
        )
    )

    assert result.status == ProcessingStatus.SUCCESS
    assert result.original_text == text
    assert RoadConditionLabel.WATERLOGGING in result.condition_labels
    assert "school" in result.landmarks
    assert result.severity == SeverityLevel.MODERATE
    assert result.location is None
    assert any("motorcycle" in v for v in result.vehicle_restrictions)
    assert any("Location coordinates are unknown" in u for u in result.uncertain_interpretations)
    assert result.confidence is None  # Rule-based matcher does not invent probabilities


def test_clear_english_report_extraction():
    text = "Fallen tree has completely blocked the road near Rampur village bridge since morning."
    extractor = RuleBasedReportExtractor()
    result = extractor.extract(
        ReportExtractionRequest(report_id="ex-002", text=text, language=LanguageCode.EN)
    )

    assert result.status == ProcessingStatus.SUCCESS
    assert RoadConditionLabel.OBSTRUCTION in result.condition_labels
    assert result.severity == SeverityLevel.CRITICAL
    assert "bridge" in result.landmarks
    assert result.village_name == "Rampur"
    assert "since morning" in result.time_references
    assert result.obstruction_details is not None
    assert result.location is None


def test_mixed_language_hinglish_report_extraction():
    text = "Primary school ke paas bahut paani bhara hai aur mud bhi hai, ambulance nahi ja sakti."
    extractor = RuleBasedReportExtractor()
    result = extractor.extract(
        ReportExtractionRequest(report_id="ex-003", text=text, language=LanguageCode.HI_EN)
    )

    assert result.status == ProcessingStatus.SUCCESS
    assert RoadConditionLabel.WATERLOGGING in result.condition_labels
    assert RoadConditionLabel.MUD in result.condition_labels
    assert "primary school" in result.landmarks
    assert "school" not in result.landmarks  # No duplicate when 'primary school' matched
    assert result.waterlogging_or_mud_description is not None
    assert any("ambulance" in v for v in result.vehicle_restrictions)


def test_missing_landmark_is_reported_as_uncertain():
    extractor = RuleBasedReportExtractor()
    result = extractor.extract(
        ReportExtractionRequest(
            report_id="ex-004",
            text="There are big potholes on the road after rain.",
            language=LanguageCode.EN,
        )
    )

    assert result.status == ProcessingStatus.SUCCESS
    assert RoadConditionLabel.POTHOLE in result.condition_labels
    assert result.landmarks == []
    assert any("No landmark" in u for u in result.uncertain_interpretations)
    assert result.uncertainty.level == UncertaintyLevel.MEDIUM


def test_vague_condition_is_marked_uncertain():
    extractor = RuleBasedReportExtractor()
    result = extractor.extract(
        ReportExtractionRequest(
            report_id="ex-005",
            text="Road condition is very kharab, big problem.",
            language=LanguageCode.HI_EN,
        )
    )

    assert result.status == ProcessingStatus.UNCERTAIN
    assert result.condition_labels == [RoadConditionLabel.UNCERTAIN]
    assert result.uncertainty.level == UncertaintyLevel.HIGH
    assert any("vague complaint language" in u for u in result.uncertain_interpretations)


def test_empty_input_fails_cleanly():
    extractor = RuleBasedReportExtractor()
    result = extractor.extract(ReportExtractionRequest(report_id="ex-006", text="   "))

    assert result.status == ProcessingStatus.FAILED
    assert result.errors[0].code == "empty_report_text"
    assert result.uncertainty.level == UncertaintyLevel.HIGH


def test_unsupported_or_ambiguous_phrase_is_uncertain():
    extractor = RuleBasedReportExtractor()
    result = extractor.extract(
        ReportExtractionRequest(report_id="ex-007", text="Something strange happened here.")
    )

    assert result.status == ProcessingStatus.UNCERTAIN
    assert result.condition_labels == [RoadConditionLabel.UNCERTAIN]
    assert result.uncertainty.level == UncertaintyLevel.HIGH


def test_extraction_service_failure_is_handled_gracefully(monkeypatch):
    extractor = RuleBasedReportExtractor()

    def boom(request):
        raise RuntimeError("simulated parser crash")

    monkeypatch.setattr(extractor, "_extract_internal", boom)
    result = extractor.extract(
        ReportExtractionRequest(report_id="ex-008", text="Waterlogging near bridge.")
    )

    assert result.status == ProcessingStatus.FAILED
    assert result.errors[0].code == "extraction_service_error"
    assert result.uncertainty.level == UncertaintyLevel.HIGH


def test_pipeline_from_speech_transcription_success():
    tx = SpeechTranscriptionResult(
        report_id="pipe-001",
        status=ProcessingStatus.SUCCESS,
        source_type=SourceType.AI_INFERRED,
        transcript="Mandir ke paas keechad hai subah se.",
        detected_language=LanguageCode.HI_EN,
        is_incomplete_or_unclear=False,
    )
    result = extract_from_transcription(tx)

    assert result.status == ProcessingStatus.SUCCESS
    assert result.original_text == tx.transcript
    assert RoadConditionLabel.MUD in result.condition_labels
    assert "temple" in result.landmarks
    assert "subah se" in result.time_references


def test_pipeline_carries_forward_unclear_transcription_warning():
    tx = SpeechTranscriptionResult(
        report_id="pipe-002",
        status=ProcessingStatus.PARTIAL,
        source_type=SourceType.AI_INFERRED,
        transcript="bridge ke paas [unclear] waterlogging hai",
        detected_language=LanguageCode.HI_EN,
        is_incomplete_or_unclear=True,
    )
    result = extract_from_transcription(tx)

    assert RoadConditionLabel.WATERLOGGING in result.condition_labels
    assert result.uncertainty.level == UncertaintyLevel.HIGH
    assert any("incomplete or unclear" in w for w in result.warnings)


def test_pipeline_handles_failed_or_empty_transcription():
    tx = SpeechTranscriptionResult(
        report_id="pipe-003",
        status=ProcessingStatus.FAILED,
        transcript=None,
    )
    result = extract_from_transcription(tx)

    assert result.status == ProcessingStatus.FAILED
    assert result.errors[0].code == "missing_transcript_for_extraction"
