"""Lightweight Member 3 pipeline connecting Phase 3 Speech -> Phase 4 Extraction."""

from __future__ import annotations

from ..interfaces import ReportExtractor
from ..schemas import (
    GeoLocation,
    IntelligenceError,
    ProcessingStatus,
    ReportExtractionRequest,
    ReportExtractionResult,
    SourceType,
    SpeechTranscriptionResult,
    UncertaintyInfo,
    UncertaintyLevel,
)
from .extractor import EXTRACTION_DISCLAIMER, RuleBasedReportExtractor


def extract_from_transcription(
    transcription: SpeechTranscriptionResult,
    *,
    extractor: ReportExtractor | None = None,
    location: GeoLocation | None = None,
) -> ReportExtractionResult:
    """Pass a `SpeechTranscriptionResult` into a `ReportExtractor`.

    Carries forward uncertainty warnings when the underlying speech transcript
    was incomplete, unclear, or failed. Never invents missing words or location.
    """
    active_extractor = extractor or RuleBasedReportExtractor()

    if transcription.status == ProcessingStatus.FAILED or not transcription.transcript:
        return ReportExtractionResult(
            report_id=transcription.report_id,
            status=ProcessingStatus.FAILED,
            source_type=SourceType.AI_INFERRED,
            original_text=transcription.transcript,
            location=location,
            warnings=[
                EXTRACTION_DISCLAIMER,
                "Transcription failed or was empty; extraction could not proceed.",
            ],
            uncertainty=UncertaintyInfo(
                level=UncertaintyLevel.HIGH,
                summary="No usable transcript available for information extraction.",
                requires_human_review=True,
            ),
            errors=[
                IntelligenceError(
                    code="missing_transcript_for_extraction",
                    message="Cannot extract road report because transcription produced no text.",
                    module="extraction",
                    recoverable=True,
                )
            ],
        )

    result = active_extractor.extract(
        ReportExtractionRequest(
            report_id=transcription.report_id,
            text=transcription.transcript,
            language=transcription.detected_language,
            reported_at=transcription.timestamp,
            location=location,
            source_type=SourceType.AI_INFERRED,
        )
    )

    if transcription.is_incomplete_or_unclear:
        updated_warnings = list(result.warnings)
        updated_warnings.append(
            "Source audio transcript was marked incomplete or unclear; verify extracted details."
        )
        updated_uncertain = list(result.uncertain_interpretations)
        updated_uncertain.append(
            "Extraction ran on an incomplete or unclear voice transcript."
        )
        result = result.model_copy(
            update={
                "warnings": updated_warnings,
                "uncertain_interpretations": updated_uncertain,
                "uncertainty": UncertaintyInfo(
                    level=UncertaintyLevel.HIGH,
                    summary="Extracted from an unclear or incomplete transcript; human review required.",
                    requires_human_review=True,
                ),
            }
        )

    return result
