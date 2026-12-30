"""Orchestration layer connecting all GaonReach Member 3 intelligence modules.

Exposes independent, fault-isolated operations for Member 2's FastAPI backend
and a stable segment-suitability export helper for Member 4's routing engine.

Fault-isolation guarantees:
- If speech transcription fails, image analysis still runs and returns.
- If image analysis fails, speech transcription and text extraction still run.
- Missing road attributes keep passability as 'unknown' rather than 'suitable'.
"""

from __future__ import annotations

from typing import Any, Optional

from .evidence import RuleBasedEvidenceEvaluator
from .extraction import RuleBasedReportExtractor, extract_from_transcription
from .interfaces import (
    EvidenceEvaluator,
    IntelligencePipeline,
    PassabilityAssessor,
    ReportExtractor,
    SpeechTranscriber,
    VisionAnalyzer,
)
from .passability import RuleBasedPassabilityAssessor, export_segment_suitability
from .schemas import (
    CombinedIntelligenceResult,
    EvidenceAssessmentRequest,
    EvidenceAssessmentResult,
    EvidenceFreshness,
    GeoLocation,
    ImageAnalysisRequest,
    ImageAnalysisResult,
    IntelligenceError,
    PassabilityStatus,
    ProcessingStatus,
    ReportExtractionRequest,
    ReportExtractionResult,
    RoadConditionLabel,
    SeverityLevel,
    SourceType,
    SpeechTranscriptionRequest,
    SpeechTranscriptionResult,
    UncertaintyInfo,
    UncertaintyLevel,
    VehiclePassabilityRequest,
    VehiclePassabilityResult,
    VehicleType,
)
from .speech import RoadSpeechTranscriber
from .vision import RoadVisionAnalyzer

_SEVERITY_ORDER: dict[SeverityLevel, int] = {
    SeverityLevel.UNKNOWN: 0,
    SeverityLevel.NONE: 1,
    SeverityLevel.LOW: 2,
    SeverityLevel.MODERATE: 3,
    SeverityLevel.HIGH: 4,
    SeverityLevel.CRITICAL: 5,
}

# Provisional mapping to Member 2/4 terminology documented in INTEGRATION.md.
_ROUTING_SUITABILITY_MAP: dict[PassabilityStatus, str] = {
    PassabilityStatus.SUITABLE: "passable",
    PassabilityStatus.RESTRICTED: "caution",
    PassabilityStatus.UNSUITABLE: "impassable",
    PassabilityStatus.UNKNOWN: "unknown",
}


class GaonReachIntelligenceService(IntelligencePipeline):
    """Unified in-process service for GaonReach AI/ML intelligence."""

    def __init__(
        self,
        *,
        vision: VisionAnalyzer | None = None,
        speech: SpeechTranscriber | None = None,
        extractor: ReportExtractor | None = None,
        passability: PassabilityAssessor | None = None,
        evidence: EvidenceEvaluator | None = None,
    ) -> None:
        self._vision = vision or RoadVisionAnalyzer()
        self._speech = speech or RoadSpeechTranscriber()
        self._extractor = extractor or RuleBasedReportExtractor()
        self._passability = passability or RuleBasedPassabilityAssessor()
        self._evidence = evidence or RuleBasedEvidenceEvaluator()

    # ------------------------------------------------------------------
    # Independent operations (A–D)
    # ------------------------------------------------------------------

    def analyze_image(self, request: ImageAnalysisRequest) -> ImageAnalysisResult:
        """A. Analyse a citizen-submitted road photograph."""
        return self._vision.analyze(request)

    def transcribe_and_extract(
        self,
        request: SpeechTranscriptionRequest,
        *,
        location: Optional[GeoLocation] = None,
    ) -> tuple[SpeechTranscriptionResult, ReportExtractionResult]:
        """B. Transcribe a citizen audio report and extract structured facts."""
        transcription = self._speech.transcribe(request)
        extraction = extract_from_transcription(
            transcription,
            extractor=self._extractor,
            location=location,
        )
        return transcription, extraction

    def extract_text_report(
        self,
        request: ReportExtractionRequest,
    ) -> ReportExtractionResult:
        """Extract structured road facts directly from text."""
        return self._extractor.extract(request)

    def assess_vehicle_passability(
        self,
        request: VehiclePassabilityRequest,
    ) -> VehiclePassabilityResult:
        """C. Assess a road segment for a specified vehicle type."""
        return self._passability.assess(request)

    def assess_evidence(
        self,
        request: EvidenceAssessmentRequest,
    ) -> EvidenceAssessmentResult:
        """D. Assess report freshness, quality, conflicts, and duplicates."""
        return self._evidence.evaluate(request)

    def export_passability_for_routing(
        self,
        passability_result: VehiclePassabilityResult,
        *,
        evidence_result: Optional[EvidenceAssessmentResult] = None,
    ) -> dict[str, Any]:
        """Return a stable dict ready for Member 4's routing/simulation layer.

        Includes both Member 3's internal `passability` label and the mapped
        `suitability` label proposed in Member 2's provisional contract.
        """
        data = export_segment_suitability(passability_result)
        data["segment_id"] = passability_result.road_segment_id
        data["suitability"] = _ROUTING_SUITABILITY_MAP[passability_result.passability]
        data["evidence_quality"] = (
            evidence_result.evidence_quality if evidence_result is not None else "unknown"
        )
        data["freshness_status"] = (
            evidence_result.freshness.value
            if evidence_result is not None
            else EvidenceFreshness.UNKNOWN.value
        )
        data["has_conflict"] = (
            evidence_result.has_conflict if evidence_result is not None else False
        )
        return data

    # ------------------------------------------------------------------
    # E. Combined pipeline
    # ------------------------------------------------------------------

    def process(
        self,
        *,
        report_id: str,
        image_request: Optional[ImageAnalysisRequest] = None,
        speech_request: Optional[SpeechTranscriptionRequest] = None,
        extraction_request: Optional[ReportExtractionRequest] = None,
        evidence_request: Optional[EvidenceAssessmentRequest] = None,
        vehicle_types: Optional[list[VehicleType]] = None,
        road_segment_id: Optional[str] = None,
        road_width_meters: Optional[float] = None,
        road_surface: Optional[str] = None,
        location: Optional[GeoLocation] = None,
    ) -> CombinedIntelligenceResult:
        """Combine any available image, audio, text, and evidence inputs.

        Failures in one modality (e.g., speech) never prevent other modalities
        (e.g., vision) from completing.
        """
        errors: list[IntelligenceError] = []
        warnings: list[str] = []
        reasons: list[str] = []

        image_result: Optional[ImageAnalysisResult] = None
        speech_result: Optional[SpeechTranscriptionResult] = None
        extraction_result: Optional[ReportExtractionResult] = None
        evidence_result: Optional[EvidenceAssessmentResult] = None
        passability_results: list[VehiclePassabilityResult] = []

        # 1. Image analysis (isolated)
        if image_request is not None:
            image_result = self._safe_run(
                lambda: self._vision.analyze(image_request),
                module="vision",
                errors=errors,
            )
            if image_result is not None:
                warnings.extend(image_result.warnings)
                errors.extend(image_result.errors)

        # 2. Speech transcription (isolated)
        if speech_request is not None:
            speech_result = self._safe_run(
                lambda: self._speech.transcribe(speech_request),
                module="speech",
                errors=errors,
            )
            if speech_result is not None:
                warnings.extend(speech_result.warnings)
                errors.extend(speech_result.errors)

        # 3. Information extraction (from direct text OR speech transcript)
        if extraction_request is not None:
            extraction_result = self._safe_run(
                lambda: self._extractor.extract(extraction_request),
                module="extraction",
                errors=errors,
            )
        elif speech_result is not None:
            extraction_result = self._safe_run(
                lambda: extract_from_transcription(
                    speech_result,
                    extractor=self._extractor,
                    location=location,
                ),
                module="extraction",
                errors=errors,
            )

        if extraction_result is not None:
            warnings.extend(extraction_result.warnings)
            errors.extend(extraction_result.errors)

        # 4. Evidence intelligence (isolated)
        if evidence_request is not None:
            evidence_result = self._safe_run(
                lambda: self._evidence.evaluate(evidence_request),
                module="evidence",
                errors=errors,
            )
            if evidence_result is not None:
                warnings.extend(evidence_result.warnings)
                errors.extend(evidence_result.errors)

        # 5. Gather combined observations (without inventing missing details)
        observed_conditions = self._collect_conditions(image_result, extraction_result)
        combined_severity = self._collect_severity(image_result, extraction_result)
        evidence_sources = self._collect_sources(image_result, extraction_result, evidence_request)
        effective_location = (
            location
            or (extraction_request.location if extraction_request else None)
            or (image_request.location if image_request else None)
        )
        effective_segment_id = road_segment_id or (
            evidence_request.road_segment_id if evidence_request else None
        )

        # 6. Vehicle passability assessments (isolated)
        if vehicle_types and effective_segment_id:
            freshness = (
                evidence_result.freshness
                if evidence_result is not None
                else EvidenceFreshness.UNKNOWN
            )
            has_conflict = (
                evidence_result.has_conflict if evidence_result is not None else False
            )
            has_field_verification = (
                evidence_result.is_verified if evidence_result is not None else False
            )
            for vtype in vehicle_types:
                req = VehiclePassabilityRequest(
                    road_segment_id=effective_segment_id,
                    vehicle_type=vtype,
                    observed_conditions=observed_conditions,
                    severity=combined_severity,
                    road_surface=road_surface,
                    road_width_meters=road_width_meters,
                    evidence_freshness=freshness,
                    evidence_confidence=(
                        image_result.confidence
                        if image_result is not None and image_result.status == ProcessingStatus.SUCCESS
                        else None
                    ),
                    evidence_sources=evidence_sources,
                    has_field_verification=has_field_verification,
                    has_conflicting_evidence=has_conflict,
                )
                pr = self._safe_run(
                    lambda r=req: self._passability.assess(r),
                    module="passability",
                    errors=errors,
                )
                if pr is not None:
                    passability_results.append(pr)
                    warnings.extend(pr.warnings)
                    errors.extend(pr.errors)
        elif vehicle_types and not effective_segment_id:
            warnings.append(
                "Vehicle passability was skipped because no road_segment_id was provided."
            )

        # 7. Deduplicate warnings cleanly while preserving order
        deduped_warnings = list(dict.fromkeys(w for w in warnings if w))

        # 8. Determine overall status & uncertainty
        sub_results = [
            r
            for r in (image_result, speech_result, extraction_result, evidence_result)
            if r is not None
        ]
        if not sub_results and not passability_results:
            return CombinedIntelligenceResult(
                report_id=report_id,
                road_segment_id=effective_segment_id,
                status=ProcessingStatus.FAILED,
                location=effective_location,
                warnings=deduped_warnings,
                reasons=["No intelligence inputs were provided."],
                uncertainty=UncertaintyInfo(
                    level=UncertaintyLevel.HIGH,
                    summary="No inputs provided for intelligence processing.",
                    requires_human_review=True,
                ),
                errors=errors
                or [
                    IntelligenceError(
                        code="no_inputs_provided",
                        message="Provide at least one image, audio, text, or evidence input.",
                        module="pipeline",
                        recoverable=True,
                    )
                ],
            )

        statuses = [r.status for r in sub_results] + [p.status for p in passability_results]
        has_success = ProcessingStatus.SUCCESS in statuses
        has_failure = ProcessingStatus.FAILED in statuses
        has_uncertain = any(
            s in (ProcessingStatus.UNCERTAIN, ProcessingStatus.PARTIAL) for s in statuses
        )

        if has_failure and has_success:
            overall_status = ProcessingStatus.PARTIAL
            reasons.append("One or more intelligence steps failed while others succeeded.")
        elif has_failure and not has_success:
            overall_status = ProcessingStatus.FAILED
            reasons.append("All attempted intelligence steps failed.")
        elif has_uncertain:
            overall_status = ProcessingStatus.UNCERTAIN
            reasons.append("One or more steps produced uncertain or partial output.")
        else:
            overall_status = ProcessingStatus.SUCCESS
            reasons.append("All provided intelligence steps completed.")

        uncertainty_level = (
            UncertaintyLevel.HIGH
            if overall_status in (ProcessingStatus.FAILED, ProcessingStatus.PARTIAL, ProcessingStatus.UNCERTAIN)
            else UncertaintyLevel.MEDIUM
        )

        return CombinedIntelligenceResult(
            report_id=report_id,
            road_segment_id=effective_segment_id,
            status=overall_status,
            source_type=SourceType.SYSTEM_DERIVED,
            location=effective_location,
            image_analysis=image_result,
            speech_transcription=speech_result,
            report_extraction=extraction_result,
            passability_assessments=passability_results,
            evidence_assessment=evidence_result,
            confidence=None,  # Avoid presenting an unvalidated combined score
            reasons=reasons,
            warnings=deduped_warnings,
            uncertainty=UncertaintyInfo(
                level=uncertainty_level,
                summary="Combined intelligence output requires human review before critical decisions.",
                requires_human_review=True,
            ),
            errors=errors,
        )

    def _safe_run(
        self,
        fn: Any,
        *,
        module: str,
        errors: list[IntelligenceError],
    ) -> Any:
        try:
            return fn()
        except Exception as exc:
            errors.append(
                IntelligenceError(
                    code="unexpected_module_error",
                    message=f"Module '{module}' raised an unexpected error: {exc}",
                    module=module,
                    recoverable=True,
                )
            )
            return None

    @staticmethod
    def _collect_conditions(
        image_result: Optional[ImageAnalysisResult],
        extraction_result: Optional[ReportExtractionResult],
    ) -> list[RoadConditionLabel]:
        found: list[RoadConditionLabel] = []
        if image_result is not None and image_result.status != ProcessingStatus.FAILED:
            if image_result.primary_condition != RoadConditionLabel.UNKNOWN:
                found.append(image_result.primary_condition)
            for cond in image_result.conditions:
                if cond.label not in found:
                    found.append(cond.label)
        if extraction_result is not None and extraction_result.status != ProcessingStatus.FAILED:
            for label in extraction_result.condition_labels:
                if label not in found:
                    found.append(label)
        return found

    @staticmethod
    def _collect_severity(
        image_result: Optional[ImageAnalysisResult],
        extraction_result: Optional[ReportExtractionResult],
    ) -> SeverityLevel:
        candidates: list[SeverityLevel] = []
        if image_result is not None and image_result.status != ProcessingStatus.FAILED:
            candidates.append(image_result.overall_severity)
        if extraction_result is not None and extraction_result.status != ProcessingStatus.FAILED:
            candidates.append(extraction_result.severity)
        if not candidates:
            return SeverityLevel.UNKNOWN
        return max(candidates, key=lambda s: _SEVERITY_ORDER[s])

    @staticmethod
    def _collect_sources(
        image_result: Optional[ImageAnalysisResult],
        extraction_result: Optional[ReportExtractionResult],
        evidence_request: Optional[EvidenceAssessmentRequest],
    ) -> list[SourceType]:
        sources: list[SourceType] = []
        if image_result is not None and image_result.status != ProcessingStatus.FAILED:
            sources.append(image_result.source_type)
        if extraction_result is not None and extraction_result.status != ProcessingStatus.FAILED:
            sources.append(extraction_result.source_type)
        if evidence_request is not None:
            for item in evidence_request.items:
                if item.source_type not in sources:
                    sources.append(item.source_type)
        return sources
