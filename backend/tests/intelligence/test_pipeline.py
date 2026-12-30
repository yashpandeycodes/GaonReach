"""Integration tests for the GaonReach Phase 7 intelligence pipeline."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from app.intelligence.schemas import (
    EvidenceAssessmentRequest,
    EvidenceItem,
    ImageAnalysisRequest,
    LanguageCode,
    PassabilityStatus,
    ProcessingStatus,
    ReportExtractionRequest,
    RoadConditionLabel,
    SeverityLevel,
    SourceType,
    SpeechTranscriptionRequest,
    UncertaintyLevel,
    VehicleType,
)
from app.intelligence.service import GaonReachIntelligenceService
from app.intelligence.speech import (
    RoadSpeechTranscriber,
    SpeechProvider,
    SpeechProviderError,
    ValidatedAudio,
)
from app.intelligence.vision import (
    RoadVisionAnalyzer,
    ValidatedImage,
    VisionProvider,
    VisionProviderError,
)

MINIMAL_JPEG = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x01\x00H\x00H\x00\x00\xff\xd9"
MINIMAL_WAV = b"RIFF$\x00\x00\x00WAVEfmt \x10\x00\x00\x00"


class FakeVision(VisionProvider):
    def __init__(self, response: dict[str, Any] | None = None, error: Exception | None = None) -> None:
        self._response = response or {}
        self._error = error

    @property
    def model_name(self) -> str:
        return "mock-vision"

    def analyze_image(self, image: ValidatedImage, prompt: str) -> dict[str, Any]:
        if self._error:
            raise self._error
        return self._response


class FakeSpeech(SpeechProvider):
    def __init__(self, response: dict[str, Any] | None = None, error: Exception | None = None) -> None:
        self._response = response or {}
        self._error = error

    @property
    def model_name(self) -> str:
        return "mock-speech"

    def transcribe_audio(
        self,
        audio: ValidatedAudio,
        prompt: str,
        *,
        language_hint: LanguageCode = LanguageCode.UNKNOWN,
    ) -> dict[str, Any]:
        if self._error:
            raise self._error
        return self._response


def _make_service(
    vision_response: dict[str, Any] | None = None,
    vision_error: Exception | None = None,
    speech_response: dict[str, Any] | None = None,
    speech_error: Exception | None = None,
) -> GaonReachIntelligenceService:
    return GaonReachIntelligenceService(
        vision=RoadVisionAnalyzer(provider=FakeVision(vision_response, vision_error)),
        speech=RoadSpeechTranscriber(provider=FakeSpeech(speech_response, speech_error)),
    )


def test_image_only_report(tmp_path: Path):
    img = tmp_path / "road.jpg"
    img.write_bytes(MINIMAL_JPEG)
    service = _make_service(
        vision_response={
            "conditions": [{"label": "waterlogging", "confidence": 0.85, "severity": "moderate"}],
            "primary_condition": "waterlogging",
            "overall_severity": "moderate",
            "confidence": 0.85,
            "explanation": "Standing water visible on the road.",
            "is_road_image": True,
        }
    )

    result = service.process(
        report_id="int-01",
        road_segment_id="seg-10",
        image_request=ImageAnalysisRequest(report_id="int-01", image_path=str(img)),
        vehicle_types=[VehicleType.AMBULANCE],
    )

    assert result.image_analysis is not None
    assert result.image_analysis.primary_condition == RoadConditionLabel.WATERLOGGING
    assert result.speech_transcription is None
    assert result.report_extraction is None
    assert len(result.passability_assessments) == 1
    assert result.passability_assessments[0].passability == PassabilityStatus.RESTRICTED


def test_audio_only_report(tmp_path: Path):
    audio = tmp_path / "report.wav"
    audio.write_bytes(MINIMAL_WAV)
    service = _make_service(
        speech_response={
            "transcript": "स्कूल के पास पानी भरा है और बाइक निकलने में दिक्कत हो रही है।",
            "detected_language": "hi",
            "confidence": 0.86,
            "is_incomplete_or_unclear": False,
        }
    )

    tx, ext = service.transcribe_and_extract(
        SpeechTranscriptionRequest(report_id="int-02", audio_path=str(audio))
    )
    assert tx.status == ProcessingStatus.SUCCESS
    assert RoadConditionLabel.WATERLOGGING in ext.condition_labels
    assert "school" in ext.landmarks

    combined = service.process(
        report_id="int-02",
        speech_request=SpeechTranscriptionRequest(report_id="int-02", audio_path=str(audio)),
    )
    assert combined.image_analysis is None
    assert combined.report_extraction is not None
    assert combined.location is None


def test_combined_image_and_audio_report(tmp_path: Path):
    img = tmp_path / "muddy.jpg"
    img.write_bytes(MINIMAL_JPEG)
    audio = tmp_path / "voice.wav"
    audio.write_bytes(MINIMAL_WAV)
    now = datetime.now(timezone.utc)

    service = _make_service(
        vision_response={
            "conditions": [{"label": "mud", "confidence": 0.82, "severity": "moderate"}],
            "primary_condition": "mud",
            "overall_severity": "moderate",
            "confidence": 0.82,
            "explanation": "Muddy surface visible.",
            "is_road_image": True,
        },
        speech_response={
            "transcript": "Bridge ke paas keechad aur waterlogging hai.",
            "detected_language": "hi_en",
            "confidence": 0.80,
            "is_incomplete_or_unclear": False,
        },
    )

    result = service.process(
        report_id="int-03",
        road_segment_id="seg-20",
        image_request=ImageAnalysisRequest(report_id="int-03", image_path=str(img)),
        speech_request=SpeechTranscriptionRequest(report_id="int-03", audio_path=str(audio)),
        evidence_request=EvidenceAssessmentRequest(
            road_segment_id="seg-20",
            reference_time=now,
            items=[
                EvidenceItem(
                    evidence_id="e1",
                    source_type=SourceType.COMMUNITY_REPORTED,
                    observed_at=now - timedelta(hours=1),
                    condition_labels=[RoadConditionLabel.MUD],
                )
            ],
        ),
        vehicle_types=[VehicleType.TWO_WHEELER, VehicleType.AMBULANCE],
        road_width_meters=3.5,
    )

    assert result.image_analysis is not None
    assert result.speech_transcription is not None
    assert result.report_extraction is not None
    assert result.evidence_assessment is not None
    assert len(result.passability_assessments) == 2

    exported = service.export_passability_for_routing(
        result.passability_assessments[1],
        evidence_result=result.evidence_assessment,
    )
    assert exported["segment_id"] == "seg-20"
    assert exported["vehicle_type"] == "ambulance"
    assert exported["suitability"] == "caution"
    assert exported["evidence_quality"] == "moderate"


def test_speech_failure_does_not_break_image_analysis(tmp_path: Path):
    img = tmp_path / "road.jpg"
    img.write_bytes(MINIMAL_JPEG)
    audio = tmp_path / "bad.wav"
    audio.write_bytes(MINIMAL_WAV)

    service = _make_service(
        vision_response={
            "conditions": [{"label": "pothole", "confidence": 0.9, "severity": "moderate"}],
            "primary_condition": "pothole",
            "overall_severity": "moderate",
            "confidence": 0.9,
            "is_road_image": True,
        },
        speech_error=SpeechProviderError("STT service down", code="api_network_error"),
    )

    result = service.process(
        report_id="int-04",
        image_request=ImageAnalysisRequest(report_id="int-04", image_path=str(img)),
        speech_request=SpeechTranscriptionRequest(report_id="int-04", audio_path=str(audio)),
    )

    assert result.status == ProcessingStatus.PARTIAL
    assert result.image_analysis is not None
    assert result.image_analysis.status == ProcessingStatus.SUCCESS
    assert result.speech_transcription is not None
    assert result.speech_transcription.status == ProcessingStatus.FAILED
    assert any(e.code == "api_network_error" for e in result.errors)


def test_image_failure_does_not_break_text_extraction(tmp_path: Path):
    img = tmp_path / "road.jpg"
    img.write_bytes(MINIMAL_JPEG)

    service = _make_service(
        vision_error=VisionProviderError("Vision API down", code="api_http_error")
    )

    result = service.process(
        report_id="int-05",
        image_request=ImageAnalysisRequest(report_id="int-05", image_path=str(img)),
        extraction_request=ReportExtractionRequest(
            report_id="int-05",
            text="Waterlogging near primary school since morning.",
            language=LanguageCode.EN,
        ),
    )

    assert result.status == ProcessingStatus.PARTIAL
    assert result.image_analysis is not None
    assert result.image_analysis.status == ProcessingStatus.FAILED
    assert result.report_extraction is not None
    assert result.report_extraction.status == ProcessingStatus.SUCCESS
    assert RoadConditionLabel.WATERLOGGING in result.report_extraction.condition_labels


def test_uncertain_image_and_conflicting_evidence_yield_unknown_passability(tmp_path: Path):
    img = tmp_path / "blurry.jpg"
    img.write_bytes(MINIMAL_JPEG)
    now = datetime.now(timezone.utc)

    service = _make_service(
        vision_response={
            "conditions": [{"label": "uncertain", "confidence": 0.3, "severity": "unknown"}],
            "primary_condition": "uncertain",
            "overall_severity": "unknown",
            "confidence": 0.3,
            "is_road_image": True,
        }
    )

    result = service.process(
        report_id="int-06",
        road_segment_id="seg-30",
        image_request=ImageAnalysisRequest(report_id="int-06", image_path=str(img)),
        evidence_request=EvidenceAssessmentRequest(
            road_segment_id="seg-30",
            reference_time=now,
            items=[
                EvidenceItem(
                    evidence_id="e1",
                    source_type=SourceType.COMMUNITY_REPORTED,
                    observed_at=now,
                    condition_labels=[RoadConditionLabel.NORMAL],
                ),
                EvidenceItem(
                    evidence_id="e2",
                    source_type=SourceType.COMMUNITY_REPORTED,
                    observed_at=now,
                    condition_labels=[RoadConditionLabel.WATERLOGGING],
                ),
            ],
        ),
        vehicle_types=[VehicleType.AMBULANCE],
    )

    assert result.status == ProcessingStatus.UNCERTAIN
    assert result.image_analysis is not None
    assert result.image_analysis.status == ProcessingStatus.UNCERTAIN
    assert result.evidence_assessment is not None
    assert result.evidence_assessment.has_conflict is True
    assert result.passability_assessments[0].passability == PassabilityStatus.UNKNOWN
    assert result.uncertainty.level == UncertaintyLevel.HIGH


def test_incomplete_evidence_no_inputs_fails_cleanly():
    service = _make_service()
    result = service.process(report_id="int-07")

    assert result.status == ProcessingStatus.FAILED
    assert result.errors[0].code == "no_inputs_provided"
