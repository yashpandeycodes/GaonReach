"""Explainable rule-based road report information extractor."""

from __future__ import annotations

import re

from ..interfaces import ReportExtractor
from ..schemas import (
    IntelligenceError,
    ProcessingStatus,
    ReportExtractionRequest,
    ReportExtractionResult,
    RoadConditionLabel,
    SeverityLevel,
    SourceType,
    UncertaintyInfo,
    UncertaintyLevel,
)
from .rules import (
    CONDITION_PATTERNS,
    LANDMARK_TERMS,
    SEVERITY_RULES,
    TIME_TERMS,
    VEHICLE_TERMS,
    VAGUE_TERMS,
    VILLAGE_PATTERNS,
)

EXTRACTION_DISCLAIMER = (
    "Automated extraction reflects only the text provided; location coordinates "
    "and physical measurements cannot be verified from text alone."
)

_WHITESPACE_RE = re.compile(r"\s+")
_COMMON_NON_VILLAGE_WORDS = frozenset(
    {"the", "this", "that", "our", "near", "in", "at", "my", "is", "के", "इस", "मेरे", "में"}
)


def normalize_text(text: str) -> str:
    """Normalize whitespace and casing for matching without losing the original text."""
    return _WHITESPACE_RE.sub(" ", text).strip().lower()


def _phrase_matches(normalized: str, phrase: str) -> bool:
    """Match ASCII phrases on word boundaries to prevent substring false positives
    (for example, preventing 'mandi' from matching inside 'mandir').
    Non-ASCII/Devanagari phrases fall back to substring matching.
    """
    if phrase.isascii():
        return re.search(rf"\b{re.escape(phrase)}\b", normalized) is not None
    return phrase in normalized


def _match_conditions(normalized: str) -> list[RoadConditionLabel]:
    found: list[RoadConditionLabel] = []
    for label, phrases in CONDITION_PATTERNS.items():
        if any(_phrase_matches(normalized, phrase) for phrase in phrases):
            found.append(label)
    return found


def _match_severity(normalized: str) -> tuple[SeverityLevel, str | None]:
    for level, phrases in SEVERITY_RULES:
        for phrase in phrases:
            if _phrase_matches(normalized, phrase):
                return level, f"Report uses severity phrase: '{phrase}'."
    return SeverityLevel.UNKNOWN, None


def _match_landmarks(normalized: str) -> list[str]:
    found: list[str] = []
    for canonical, phrases in LANDMARK_TERMS.items():
        if any(_phrase_matches(normalized, phrase) for phrase in phrases):
            # Avoid duplicating 'school' when 'primary school' already matched.
            if canonical == "school" and "primary school" in found:
                continue
            found.append(canonical)
    return found


def _match_village(original: str) -> str | None:
    for pattern in VILLAGE_PATTERNS:
        match = pattern.search(original)
        if match:
            candidate = match.group(1).strip(".,;:!?।")
            if candidate and candidate.lower() not in _COMMON_NON_VILLAGE_WORDS:
                return candidate
    return None


def _match_time_references(normalized: str) -> list[str]:
    found: list[str] = []
    for phrase in TIME_TERMS:
        if phrase in normalized and phrase not in found:
            found.append(phrase)
    return found


def _match_vehicles(normalized: str) -> list[str]:
    found: list[str] = []
    for vehicle, phrases in VEHICLE_TERMS.items():
        if any(phrase in normalized for phrase in phrases):
            found.append(vehicle)
    return found


class RuleBasedReportExtractor(ReportExtractor):
    """Lightweight, explainable extractor for Hindi, English, and Hinglish reports.

    Key guarantees:
    - Always preserves `original_text`.
    - Never invents coordinates, landmarks, or physical measurements.
    - Separates `extracted_facts` from `uncertain_interpretations`.
    """

    def extract(self, request: ReportExtractionRequest) -> ReportExtractionResult:
        try:
            return self._extract_internal(request)
        except Exception as exc:  # Defensive boundary for service failure
            return ReportExtractionResult(
                report_id=request.report_id,
                status=ProcessingStatus.FAILED,
                source_type=SourceType.AI_INFERRED,
                original_text=request.text,
                location=request.location,
                warnings=[EXTRACTION_DISCLAIMER],
                uncertainty=UncertaintyInfo(
                    level=UncertaintyLevel.HIGH,
                    summary="Extraction failed due to an internal error; manual review required.",
                    requires_human_review=True,
                ),
                errors=[
                    IntelligenceError(
                        code="extraction_service_error",
                        message=f"Report extraction failed: {exc}",
                        module="extraction",
                        recoverable=True,
                    )
                ],
            )

    def _extract_internal(self, request: ReportExtractionRequest) -> ReportExtractionResult:
        original = request.text or ""
        if not original.strip():
            return ReportExtractionResult(
                report_id=request.report_id,
                status=ProcessingStatus.FAILED,
                source_type=SourceType.AI_INFERRED,
                original_text=original,
                location=request.location,
                warnings=[EXTRACTION_DISCLAIMER],
                uncertainty=UncertaintyInfo(
                    level=UncertaintyLevel.HIGH,
                    summary="Empty report text; nothing could be extracted.",
                    requires_human_review=True,
                ),
                errors=[
                    IntelligenceError(
                        code="empty_report_text",
                        message="Report text is empty or contains only whitespace.",
                        module="extraction",
                        recoverable=True,
                    )
                ],
            )

        normalized = normalize_text(original)
        conditions = _match_conditions(normalized)
        severity, severity_description = _match_severity(normalized)
        landmarks = _match_landmarks(normalized)
        village_name = _match_village(original)
        time_refs = _match_time_references(normalized)
        vehicles = _match_vehicles(normalized)
        has_vague_term = any(term in normalized for term in VAGUE_TERMS)

        facts: list[str] = []
        uncertain: list[str] = []
        warnings: list[str] = [EXTRACTION_DISCLAIMER]
        reasons: list[str] = []

        water_mud_parts: list[str] = []
        obstruction_details: str | None = None
        vehicle_restrictions: list[str] = []

        if conditions:
            label_list = ", ".join(c.value for c in conditions)
            facts.append(f"Report mentions road condition(s): {label_list}.")
            if RoadConditionLabel.WATERLOGGING in conditions:
                water_mud_parts.append("waterlogging mentioned")
            if RoadConditionLabel.MUD in conditions:
                water_mud_parts.append("muddy surface mentioned")
            if RoadConditionLabel.OBSTRUCTION in conditions:
                obstruction_details = "Obstruction or blocked passage mentioned in report."
        else:
            conditions = [RoadConditionLabel.UNCERTAIN]
            if has_vague_term:
                uncertain.append(
                    "Report uses vague complaint language without specifying the exact road condition."
                )
            else:
                uncertain.append(
                    "No recognized road-condition keywords found; report may be ambiguous or unsupported."
                )

        if landmarks:
            facts.append(f"Report references landmark(s): {', '.join(landmarks)}.")
        else:
            uncertain.append("No landmark was explicitly mentioned in the report.")

        if village_name:
            facts.append(f"Report explicitly names village: {village_name}.")

        if time_refs:
            facts.append(f"Report mentions time reference(s): {', '.join(time_refs)}.")

        if vehicles:
            for vehicle in vehicles:
                vehicle_restrictions.append(
                    f"Movement/impact involving '{vehicle}' mentioned in report."
                )
            facts.append(f"Vehicle(s) mentioned: {', '.join(vehicles)}.")
            uncertain.append(
                "Actual passability for vehicles cannot be confirmed from text alone."
            )

        if severity == SeverityLevel.UNKNOWN:
            uncertain.append("Verified severity is unknown from the provided text.")
        else:
            uncertain.append(
                "Severity is inferred only from wording and is not field-verified."
            )

        if request.location is None:
            uncertain.append("Location coordinates are unknown (not provided).")

        is_uncertain_condition = conditions == [RoadConditionLabel.UNCERTAIN]
        if is_uncertain_condition:
            status = ProcessingStatus.UNCERTAIN
            uncertainty_level = UncertaintyLevel.HIGH
            summary = "Text did not match a clear road condition; human review required."
            reasons.append("No specific supported road-condition terms were matched.")
        elif not landmarks or severity == SeverityLevel.UNKNOWN:
            status = ProcessingStatus.SUCCESS
            uncertainty_level = UncertaintyLevel.MEDIUM
            summary = "Key details extracted, but some context (landmark, severity, or coordinates) is missing."
            reasons.append("Rule-based extraction matched supported terms in the report text.")
        else:
            status = ProcessingStatus.SUCCESS
            uncertainty_level = UncertaintyLevel.LOW
            summary = "Structured terms extracted from report text; verify before operational use."
            reasons.append("Rule-based extraction matched condition, landmark, and severity wording.")

        return ReportExtractionResult(
            report_id=request.report_id,
            status=status,
            source_type=SourceType.AI_INFERRED,
            original_text=original,
            condition_labels=conditions,
            severity=severity,
            severity_description=severity_description,
            landmarks=landmarks,
            village_name=village_name,
            time_references=time_refs,
            obstruction_details=obstruction_details,
            waterlogging_or_mud_description="; ".join(water_mud_parts) if water_mud_parts else None,
            vehicle_restrictions=vehicle_restrictions,
            extracted_facts=facts,
            uncertain_interpretations=uncertain,
            location=request.location,
            confidence=None,  # Rule-based matcher does not produce a calibrated probability
            reasons=reasons,
            warnings=warnings,
            uncertainty=UncertaintyInfo(
                level=uncertainty_level,
                summary=summary,
                requires_human_review=True,
            ),
        )
