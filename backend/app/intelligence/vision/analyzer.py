"""Road-image analyzer implementing the Phase 1 VisionAnalyzer interface."""

from __future__ import annotations

from typing import Any

from ..interfaces import VisionAnalyzer
from ..schemas import (
    DetectedCondition,
    ImageAnalysisRequest,
    ImageAnalysisResult,
    IntelligenceError,
    ProcessingStatus,
    RoadConditionLabel,
    SeverityLevel,
    SourceType,
    UncertaintyInfo,
    UncertaintyLevel,
)
from .provider import GeminiVisionProvider, VisionProvider, VisionProviderError, load_vision_prompt
from .validation import DEFAULT_MAX_IMAGE_BYTES, ImageValidationError, validate_image_file

LOW_CONFIDENCE_THRESHOLD = 0.60
SAFETY_DISCLAIMER = (
    "AI visual observations are not verified facts and cannot guarantee safe passage."
)


def _safe_condition_label(raw: Any) -> RoadConditionLabel:
    if isinstance(raw, str):
        normalized = raw.strip().lower()
        try:
            return RoadConditionLabel(normalized)
        except ValueError:
            return RoadConditionLabel.UNCERTAIN
    return RoadConditionLabel.UNCERTAIN


def _safe_severity(raw: Any) -> SeverityLevel:
    if isinstance(raw, str):
        normalized = raw.strip().lower()
        try:
            return SeverityLevel(normalized)
        except ValueError:
            return SeverityLevel.UNKNOWN
    return SeverityLevel.UNKNOWN


def _safe_confidence(raw: Any) -> float | None:
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        return max(0.0, min(1.0, float(raw)))
    return None


def _uncertainty_for(confidence: float | None, is_uncertain: bool) -> UncertaintyInfo:
    if is_uncertain or confidence is None or confidence < LOW_CONFIDENCE_THRESHOLD:
        return UncertaintyInfo(
            level=UncertaintyLevel.HIGH,
            summary="Visual evidence is insufficient or low-confidence; human review is recommended.",
            requires_human_review=True,
        )
    if confidence < 0.85:
        return UncertaintyInfo(
            level=UncertaintyLevel.MEDIUM,
            summary="Moderate-confidence AI observation from a single photo; verify before critical decisions.",
            requires_human_review=True,
        )
    return UncertaintyInfo(
        level=UncertaintyLevel.LOW,
        summary="Clear visual pattern detected, but a single photo cannot confirm full road safety.",
        requires_human_review=True,
    )


class RoadVisionAnalyzer(VisionAnalyzer):
    """Analyses uploaded road photographs and returns structured predictions.

    Supports any `VisionProvider` backend; defaults to `GeminiVisionProvider`.
    """

    def __init__(
        self,
        *,
        provider: VisionProvider | None = None,
        max_image_bytes: int = DEFAULT_MAX_IMAGE_BYTES,
        low_confidence_threshold: float = LOW_CONFIDENCE_THRESHOLD,
        prompt: str | None = None,
    ) -> None:
        self._provider = provider or GeminiVisionProvider()
        self._max_image_bytes = max_image_bytes
        self._low_confidence_threshold = low_confidence_threshold
        self._prompt = prompt

    def analyze(self, request: ImageAnalysisRequest) -> ImageAnalysisResult:
        if not request.image_path:
            if request.image_url:
                return self._error_result(
                    request.report_id,
                    code="image_url_not_supported",
                    message="Remote image_url fetching is not implemented yet; provide a local image_path.",
                    status=ProcessingStatus.NOT_IMPLEMENTED,
                )
            return self._error_result(
                request.report_id,
                code="missing_image_input",
                message="No image_path was provided for analysis.",
            )

        try:
            validated = validate_image_file(
                request.image_path,
                max_bytes=self._max_image_bytes,
            )
        except ImageValidationError as exc:
            return self._error_result(
                request.report_id,
                code=exc.code,
                message=exc.message,
            )

        try:
            prompt = self._prompt if self._prompt is not None else load_vision_prompt()
            raw_output = self._provider.analyze_image(validated, prompt)
        except VisionProviderError as exc:
            return self._error_result(
                request.report_id,
                code=exc.code,
                message=exc.message,
                model_name=self._provider.model_name,
            )

        return self._build_result(request.report_id, raw_output)

    def _build_result(
        self,
        report_id: str,
        raw: dict[str, Any],
    ) -> ImageAnalysisResult:
        is_road_image = raw.get("is_road_image", True)
        conditions: list[DetectedCondition] = []

        raw_conditions = raw.get("conditions")
        if isinstance(raw_conditions, list):
            for item in raw_conditions:
                if not isinstance(item, dict):
                    continue
                conf = _safe_confidence(item.get("confidence"))
                if conf is None:
                    continue
                conditions.append(
                    DetectedCondition(
                        label=_safe_condition_label(item.get("label")),
                        confidence=conf,
                        severity=_safe_severity(item.get("severity")),
                        notes=item.get("notes") if isinstance(item.get("notes"), str) else None,
                    )
                )

        primary = _safe_condition_label(raw.get("primary_condition"))
        if primary == RoadConditionLabel.UNKNOWN and conditions:
            primary = conditions[0].label

        overall_severity = _safe_severity(raw.get("overall_severity"))
        confidence = _safe_confidence(raw.get("confidence"))
        if confidence is None and conditions:
            confidence = conditions[0].confidence

        warnings: list[str] = [SAFETY_DISCLAIMER]
        raw_warnings = raw.get("warnings")
        if isinstance(raw_warnings, list):
            warnings.extend(w for w in raw_warnings if isinstance(w, str) and w.strip())

        reasons: list[str] = []
        explanation = raw.get("explanation")
        if isinstance(explanation, str) and explanation.strip():
            reasons.append(explanation.strip())

        is_uncertain = (
            is_road_image is False
            or primary in (RoadConditionLabel.UNCERTAIN, RoadConditionLabel.UNKNOWN)
            or not conditions
            or confidence is None
            or confidence < self._low_confidence_threshold
        )

        if is_road_image is False:
            primary = RoadConditionLabel.UNCERTAIN
            overall_severity = SeverityLevel.UNKNOWN
            warnings.append("Image may not show a road or is unsuitable for road analysis.")
        elif confidence is not None and confidence < self._low_confidence_threshold:
            warnings.append(
                f"Low confidence ({confidence:.2f} < {self._low_confidence_threshold:.2f}); treating result as uncertain."
            )

        status = ProcessingStatus.UNCERTAIN if is_uncertain else ProcessingStatus.SUCCESS
        return ImageAnalysisResult(
            report_id=report_id,
            status=status,
            source_type=SourceType.AI_INFERRED,
            conditions=conditions,
            primary_condition=primary,
            overall_severity=overall_severity,
            confidence=confidence,
            model_name=self._provider.model_name,
            reasons=reasons,
            warnings=warnings,
            uncertainty=_uncertainty_for(confidence, is_uncertain),
        )

    def _error_result(
        self,
        report_id: str,
        *,
        code: str,
        message: str,
        status: ProcessingStatus = ProcessingStatus.FAILED,
        model_name: str | None = None,
    ) -> ImageAnalysisResult:
        return ImageAnalysisResult(
            report_id=report_id,
            status=status,
            source_type=SourceType.AI_INFERRED,
            primary_condition=RoadConditionLabel.UNKNOWN,
            overall_severity=SeverityLevel.UNKNOWN,
            model_name=model_name,
            warnings=[SAFETY_DISCLAIMER],
            uncertainty=UncertaintyInfo(
                level=UncertaintyLevel.HIGH,
                summary="Image could not be reliably analyzed; manual review required.",
                requires_human_review=True,
            ),
            errors=[
                IntelligenceError(
                    code=code,
                    message=message,
                    module="vision",
                    recoverable=True,
                )
            ],
        )
