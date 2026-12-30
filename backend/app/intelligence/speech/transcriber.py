"""Voice report transcriber implementing the Phase 1 SpeechTranscriber interface."""

from __future__ import annotations

from typing import Any

from ..interfaces import SpeechTranscriber
from ..schemas import (
    IntelligenceError,
    LanguageCode,
    ProcessingStatus,
    SourceType,
    SpeechTranscriptionRequest,
    SpeechTranscriptionResult,
    UncertaintyInfo,
    UncertaintyLevel,
)
from .provider import (
    GeminiSpeechProvider,
    SpeechProvider,
    SpeechProviderError,
    load_speech_prompt,
)
from .validation import DEFAULT_MAX_AUDIO_BYTES, AudioValidationError, validate_audio_file

LOW_CONFIDENCE_THRESHOLD = 0.60
TRANSCRIPTION_DISCLAIMER = (
    "Automated speech transcription may contain errors; verify unclear words before acting."
)


def _safe_language(raw: Any, fallback: LanguageCode) -> LanguageCode:
    if isinstance(raw, str):
        normalized = raw.strip().lower().replace("-", "_")
        try:
            return LanguageCode(normalized)
        except ValueError:
            return fallback
    return fallback


def _safe_confidence(raw: Any) -> float | None:
    """Return a valid [0, 1] confidence only if the provider actually supplied one."""
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        return max(0.0, min(1.0, float(raw)))
    return None


class RoadSpeechTranscriber(SpeechTranscriber):
    """Validates citizen voice recordings and returns structured transcripts.

    Supports any `SpeechProvider`; defaults to `GeminiSpeechProvider`.
    Does not fabricate missing words or fake confidence scores.
    """

    def __init__(
        self,
        *,
        provider: SpeechProvider | None = None,
        max_audio_bytes: int = DEFAULT_MAX_AUDIO_BYTES,
        low_confidence_threshold: float = LOW_CONFIDENCE_THRESHOLD,
        prompt: str | None = None,
    ) -> None:
        self._provider = provider or GeminiSpeechProvider()
        self._max_audio_bytes = max_audio_bytes
        self._low_confidence_threshold = low_confidence_threshold
        self._prompt = prompt

    def transcribe(self, request: SpeechTranscriptionRequest) -> SpeechTranscriptionResult:
        if not request.audio_path:
            if request.audio_url:
                return self._error_result(
                    request.report_id,
                    code="audio_url_not_supported",
                    message="Remote audio_url fetching is not implemented yet; provide a local audio_path.",
                    status=ProcessingStatus.NOT_IMPLEMENTED,
                )
            return self._error_result(
                request.report_id,
                code="missing_audio_input",
                message="No audio_path was provided for transcription.",
            )

        try:
            validated = validate_audio_file(
                request.audio_path,
                max_bytes=self._max_audio_bytes,
            )
        except AudioValidationError as exc:
            return self._error_result(
                request.report_id,
                code=exc.code,
                message=exc.message,
            )

        try:
            prompt = self._prompt if self._prompt is not None else load_speech_prompt()
            raw_output = self._provider.transcribe_audio(
                validated,
                prompt,
                language_hint=request.language_hint,
            )
        except SpeechProviderError as exc:
            return self._error_result(
                request.report_id,
                code=exc.code,
                message=exc.message,
                model_name=self._provider.model_name,
            )

        return self._build_result(
            request.report_id,
            raw_output,
            language_hint=request.language_hint,
        )

    def _build_result(
        self,
        report_id: str,
        raw: dict[str, Any],
        *,
        language_hint: LanguageCode,
    ) -> SpeechTranscriptionResult:
        raw_transcript = raw.get("transcript")
        transcript = raw_transcript.strip() if isinstance(raw_transcript, str) else ""

        detected_language = _safe_language(raw.get("detected_language"), language_hint)
        confidence = _safe_confidence(raw.get("confidence"))
        flagged_unclear = bool(raw.get("is_incomplete_or_unclear", False))
        has_unclear_marker = "[unclear]" in transcript.lower()
        is_empty = transcript == ""

        warnings: list[str] = [TRANSCRIPTION_DISCLAIMER]
        raw_warnings = raw.get("warnings")
        if isinstance(raw_warnings, list):
            warnings.extend(w for w in raw_warnings if isinstance(w, str) and w.strip())

        reasons: list[str] = []
        is_low_conf = confidence is not None and confidence < self._low_confidence_threshold
        is_incomplete_or_unclear = flagged_unclear or has_unclear_marker or is_empty

        if is_empty:
            reasons.append("No intelligible speech was detected in the recording.")
            warnings.append("Transcription is empty; ask the citizen to re-record clearly.")
        elif has_unclear_marker or flagged_unclear:
            reasons.append("Parts of the audio were unclear or incomplete; missing words were not fabricated.")

        if is_low_conf and confidence is not None:
            warnings.append(
                f"Low confidence ({confidence:.2f} < {self._low_confidence_threshold:.2f}); manual review recommended."
            )

        if confidence is None:
            warnings.append(
                "Underlying speech provider did not return a calibrated confidence score."
            )

        if is_empty:
            status = ProcessingStatus.UNCERTAIN
            uncertainty_level = UncertaintyLevel.HIGH
            summary = "Audio contained no intelligible speech; manual follow-up needed."
        elif is_incomplete_or_unclear or is_low_conf:
            status = ProcessingStatus.PARTIAL if transcript else ProcessingStatus.UNCERTAIN
            uncertainty_level = UncertaintyLevel.HIGH
            summary = "Transcript is incomplete, unclear, or low-confidence; human review required."
        elif confidence is None:
            status = ProcessingStatus.SUCCESS
            uncertainty_level = UncertaintyLevel.MEDIUM
            summary = "Transcript produced without a calibrated confidence score; verify key details."
        elif confidence < 0.85:
            status = ProcessingStatus.SUCCESS
            uncertainty_level = UncertaintyLevel.MEDIUM
            summary = "Moderate-confidence transcription; verify landmarks and road conditions."
        else:
            status = ProcessingStatus.SUCCESS
            uncertainty_level = UncertaintyLevel.LOW
            summary = "Clear transcription detected; still verify before critical decisions."

        return SpeechTranscriptionResult(
            report_id=report_id,
            status=status,
            source_type=SourceType.AI_INFERRED,
            transcript=transcript or None,
            detected_language=detected_language,
            confidence=confidence,
            is_incomplete_or_unclear=is_incomplete_or_unclear,
            model_name=self._provider.model_name,
            reasons=reasons,
            warnings=warnings,
            uncertainty=UncertaintyInfo(
                level=uncertainty_level,
                summary=summary,
                requires_human_review=True,
            ),
        )

    def _error_result(
        self,
        report_id: str,
        *,
        code: str,
        message: str,
        status: ProcessingStatus = ProcessingStatus.FAILED,
        model_name: str | None = None,
    ) -> SpeechTranscriptionResult:
        return SpeechTranscriptionResult(
            report_id=report_id,
            status=status,
            source_type=SourceType.AI_INFERRED,
            transcript=None,
            detected_language=LanguageCode.UNKNOWN,
            is_incomplete_or_unclear=True,
            model_name=model_name,
            warnings=[TRANSCRIPTION_DISCLAIMER],
            uncertainty=UncertaintyInfo(
                level=UncertaintyLevel.HIGH,
                summary="Audio could not be transcribed; manual review or re-recording required.",
                requires_human_review=True,
            ),
            errors=[
                IntelligenceError(
                    code=code,
                    message=message,
                    module="speech",
                    recoverable=True,
                )
            ],
        )
