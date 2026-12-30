"""Unit tests for the GaonReach voice intelligence / speech module (Phase 3).

All tests use minimal synthetic audio headers and mock providers so no API key,
internet connection, or paid service is required.
"""

from pathlib import Path
from typing import Any

from app.intelligence.schemas import (
    LanguageCode,
    ProcessingStatus,
    SourceType,
    SpeechTranscriptionRequest,
    UncertaintyLevel,
)
from app.intelligence.speech import (
    GeminiSpeechProvider,
    RoadSpeechTranscriber,
    SpeechProvider,
    SpeechProviderError,
    ValidatedAudio,
)

# Minimal valid audio headers (magic bytes) for testing validation cleanly.
MINIMAL_WAV = b"RIFF$\x00\x00\x00WAVEfmt \x10\x00\x00\x00"
MINIMAL_MP3 = b"ID3\x03\x00\x00\x00\x00\x00\x00"
MINIMAL_OGG = b"OggS\x00\x02\x00\x00\x00\x00"


class FakeSpeechProvider(SpeechProvider):
    """Test double returning canned transcripts or raising errors."""

    def __init__(self, response: dict[str, Any] | None = None, error: Exception | None = None) -> None:
        self._response = response or {}
        self._error = error

    @property
    def model_name(self) -> str:
        return "mock-speech-v1"

    def transcribe_audio(
        self,
        audio: ValidatedAudio,
        prompt: str,
        *,
        language_hint: LanguageCode = LanguageCode.UNKNOWN,
    ) -> dict[str, Any]:
        if self._error is not None:
            raise self._error
        return self._response


def _write_audio(tmp_path: Path, name: str, content: bytes) -> Path:
    path = tmp_path / name
    path.write_bytes(content)
    return path


def test_valid_hindi_audio_transcription(tmp_path: Path):
    audio = _write_audio(tmp_path, "report_hi.wav", MINIMAL_WAV)
    provider = FakeSpeechProvider(
        response={
            "transcript": "स्कूल के पास सड़क पर बहुत पानी भरा है।",
            "detected_language": "hi",
            "confidence": None,
            "is_incomplete_or_unclear": False,
            "warnings": [],
        }
    )
    transcriber = RoadSpeechTranscriber(provider=provider)
    result = transcriber.transcribe(
        SpeechTranscriptionRequest(
            report_id="sp-001",
            audio_path=str(audio),
            language_hint=LanguageCode.HI,
        )
    )

    assert result.status == ProcessingStatus.SUCCESS
    assert result.source_type == SourceType.AI_INFERRED
    assert result.detected_language == LanguageCode.HI
    assert result.transcript == "स्कूल के पास सड़क पर बहुत पानी भरा है।"
    assert result.confidence is None  # Never fabricated when provider omits it
    assert result.is_incomplete_or_unclear is False
    assert result.uncertainty.level == UncertaintyLevel.MEDIUM
    assert result.uncertainty.requires_human_review is True
    assert any("did not return a calibrated confidence score" in w for w in result.warnings)


def test_valid_english_audio_transcription(tmp_path: Path):
    audio = _write_audio(tmp_path, "report_en.mp3", MINIMAL_MP3)
    provider = FakeSpeechProvider(
        response={
            "transcript": "There is heavy mud near the bus stand.",
            "detected_language": "en",
            "confidence": 0.9,
            "is_incomplete_or_unclear": False,
            "warnings": [],
        }
    )
    transcriber = RoadSpeechTranscriber(provider=provider)
    result = transcriber.transcribe(
        SpeechTranscriptionRequest(
            report_id="sp-002",
            audio_path=str(audio),
            language_hint=LanguageCode.EN,
        )
    )

    assert result.status == ProcessingStatus.SUCCESS
    assert result.detected_language == LanguageCode.EN
    assert result.confidence == 0.9
    assert result.uncertainty.level == UncertaintyLevel.LOW
    assert result.errors == []


def test_mixed_hindi_english_audio_transcription(tmp_path: Path):
    audio = _write_audio(tmp_path, "report_hinglish.ogg", MINIMAL_OGG)
    provider = FakeSpeechProvider(
        response={
            "transcript": "Main road pe waterlogging hai near primary school.",
            "detected_language": "hi_en",
            "confidence": 0.78,
            "is_incomplete_or_unclear": False,
            "warnings": [],
        }
    )
    transcriber = RoadSpeechTranscriber(provider=provider)
    result = transcriber.transcribe(
        SpeechTranscriptionRequest(report_id="sp-003", audio_path=str(audio))
    )

    assert result.status == ProcessingStatus.SUCCESS
    assert result.detected_language == LanguageCode.HI_EN
    assert result.confidence == 0.78


def test_invalid_audio_format_fails_cleanly(tmp_path: Path):
    bad = _write_audio(tmp_path, "report.pdf", b"%PDF-1.4")
    transcriber = RoadSpeechTranscriber(provider=FakeSpeechProvider())
    result = transcriber.transcribe(
        SpeechTranscriptionRequest(report_id="sp-004", audio_path=str(bad))
    )

    assert result.status == ProcessingStatus.FAILED
    assert result.errors[0].code == "unsupported_audio_format"


def test_empty_and_corrupted_audio_fail_cleanly(tmp_path: Path):
    empty = _write_audio(tmp_path, "empty.wav", b"")
    corrupt = _write_audio(tmp_path, "corrupt.wav", b"plain text pretending to be wav")
    mismatch = _write_audio(tmp_path, "wrong.wav", MINIMAL_MP3)

    transcriber = RoadSpeechTranscriber(provider=FakeSpeechProvider())

    res_empty = transcriber.transcribe(SpeechTranscriptionRequest(report_id="sp-005a", audio_path=str(empty)))
    res_corrupt = transcriber.transcribe(SpeechTranscriptionRequest(report_id="sp-005b", audio_path=str(corrupt)))
    res_mismatch = transcriber.transcribe(SpeechTranscriptionRequest(report_id="sp-005c", audio_path=str(mismatch)))

    assert res_empty.errors[0].code == "empty_audio"
    assert res_corrupt.errors[0].code == "corrupted_audio"
    assert res_mismatch.errors[0].code == "mime_mismatch"


def test_unavailable_speech_service_fails_gracefully(tmp_path: Path):
    audio = _write_audio(tmp_path, "report.wav", MINIMAL_WAV)
    provider = FakeSpeechProvider(
        error=SpeechProviderError("Service unavailable", code="api_network_error")
    )
    transcriber = RoadSpeechTranscriber(provider=provider)
    result = transcriber.transcribe(
        SpeechTranscriptionRequest(report_id="sp-006", audio_path=str(audio))
    )

    assert result.status == ProcessingStatus.FAILED
    assert result.model_name == "mock-speech-v1"
    assert result.errors[0].code == "api_network_error"
    assert result.uncertainty.level == UncertaintyLevel.HIGH


def test_unclear_and_empty_transcriptions_are_flagged(tmp_path: Path):
    audio = _write_audio(tmp_path, "noisy.wav", MINIMAL_WAV)

    empty_tx = RoadSpeechTranscriber(
        provider=FakeSpeechProvider(
            response={
                "transcript": "",
                "detected_language": "unknown",
                "confidence": None,
                "is_incomplete_or_unclear": True,
                "warnings": ["Heavy wind noise."],
            }
        )
    )
    res_empty = empty_tx.transcribe(SpeechTranscriptionRequest(report_id="sp-007a", audio_path=str(audio)))
    assert res_empty.status == ProcessingStatus.UNCERTAIN
    assert res_empty.transcript is None
    assert res_empty.is_incomplete_or_unclear is True
    assert res_empty.uncertainty.level == UncertaintyLevel.HIGH

    partial_tx = RoadSpeechTranscriber(
        provider=FakeSpeechProvider(
            response={
                "transcript": "pul ke paas [unclear] band hai",
                "detected_language": "hi",
                "confidence": 0.45,
                "is_incomplete_or_unclear": True,
                "warnings": [],
            }
        )
    )
    res_partial = partial_tx.transcribe(SpeechTranscriptionRequest(report_id="sp-007b", audio_path=str(audio)))
    assert res_partial.status == ProcessingStatus.PARTIAL
    assert res_partial.is_incomplete_or_unclear is True
    assert res_partial.uncertainty.level == UncertaintyLevel.HIGH
    assert any("Low confidence" in w for w in res_partial.warnings)


def test_gemini_speech_provider_requires_env_api_key(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    audio = _write_audio(tmp_path, "report.wav", MINIMAL_WAV)
    transcriber = RoadSpeechTranscriber(provider=GeminiSpeechProvider())
    result = transcriber.transcribe(
        SpeechTranscriptionRequest(report_id="sp-008", audio_path=str(audio))
    )

    assert result.status == ProcessingStatus.FAILED
    assert result.errors[0].code == "missing_api_key"
