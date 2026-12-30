"""Transparent rule-based evidence intelligence evaluator.

Assessments keep community-reported, AI-inferred, field-verified, and
administrator-reviewed evidence strictly separate. Original evidence is
never deleted or silently overwritten.
"""

from __future__ import annotations

from datetime import datetime, timezone

from ..interfaces import EvidenceEvaluator
from ..schemas import (
    EvidenceAssessmentRequest,
    EvidenceAssessmentResult,
    EvidenceFreshness,
    EvidenceItem,
    IntelligenceError,
    ProcessingStatus,
    RoadConditionLabel,
    SeverityLevel,
    SourceType,
    UncertaintyInfo,
    UncertaintyLevel,
)

EVIDENCE_DISCLAIMER = (
    "Evidence quality is a qualitative rule-based indicator, not a scientifically "
    "calibrated probability. Conditions can change rapidly, especially during monsoon."
)

_HAZARD_LABELS = frozenset(
    {
        RoadConditionLabel.POTHOLE,
        RoadConditionLabel.WATERLOGGING,
        RoadConditionLabel.MUD,
        RoadConditionLabel.DAMAGED_SURFACE,
        RoadConditionLabel.EROSION,
        RoadConditionLabel.NARROW_PASSAGE,
        RoadConditionLabel.OBSTRUCTION,
    }
)


def _normalize_dt(dt: datetime) -> datetime:
    """Ensure datetime is timezone-aware UTC for safe subtraction."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _classify_freshness(
    age_hours: float,
    *,
    fresh_hours: float,
    aging_hours: float,
) -> EvidenceFreshness:
    if age_hours < 0:
        return EvidenceFreshness.UNKNOWN
    if age_hours <= fresh_hours:
        return EvidenceFreshness.FRESH
    if age_hours <= aging_hours:
        return EvidenceFreshness.AGING
    return EvidenceFreshness.STALE


class RuleBasedEvidenceEvaluator(EvidenceEvaluator):
    """Evaluates freshness, duplicates, conflicts, and verification status.

    Parameters:
    - fresh_hours: max age (hours) considered 'fresh' in normal weather.
    - aging_hours: max age (hours) considered 'aging'; older is 'stale'.
    - monsoon_mode: when True, tightens default thresholds (2h fresh, 6h aging)
      to reflect rapidly changing rural road conditions during heavy rain.
    """

    def __init__(
        self,
        *,
        fresh_hours: float = 6.0,
        aging_hours: float = 24.0,
        monsoon_mode: bool = False,
    ) -> None:
        if monsoon_mode:
            self._fresh_hours = min(fresh_hours, 2.0)
            self._aging_hours = min(aging_hours, 6.0)
        else:
            self._fresh_hours = fresh_hours
            self._aging_hours = aging_hours
        self._monsoon_mode = monsoon_mode

    def evaluate(self, request: EvidenceAssessmentRequest) -> EvidenceAssessmentResult:
        if not request.road_segment_id.strip():
            return self._error_result(
                request.road_segment_id,
                code="missing_road_segment_id",
                message="road_segment_id cannot be empty.",
            )

        warnings: list[str] = [EVIDENCE_DISCLAIMER]
        reasons: list[str] = []
        missing_info: list[str] = []
        conflict_details: list[str] = []
        duplicate_ids: list[str] = []

        if self._monsoon_mode:
            reasons.append(
                f"Monsoon mode active: fresh <= {self._fresh_hours:.1f}h, aging <= {self._aging_hours:.1f}h."
            )

        if not request.items:
            missing_info.append("No evidence items provided for this road segment.")
            return EvidenceAssessmentResult(
                road_segment_id=request.road_segment_id,
                status=ProcessingStatus.UNCERTAIN,
                freshness=EvidenceFreshness.UNKNOWN,
                evidence_quality="unknown",
                verification_status="unverified",
                is_verified=False,
                missing_information=missing_info,
                review_recommended=True,
                reasons=["Cannot assess evidence quality without any reports or observations."],
                warnings=warnings,
                uncertainty=UncertaintyInfo(
                    level=UncertaintyLevel.HIGH,
                    summary="No evidence available; road status is unknown.",
                    requires_human_review=True,
                ),
            )

        ref_time = _normalize_dt(request.reference_time)

        # --- 1. Validate records & separate counts by provenance ---
        valid_items: list[EvidenceItem] = []
        invalid_count = 0
        community_count = 0
        ai_count = 0
        field_count = 0
        admin_count = 0

        for item in request.items:
            if not item.evidence_id.strip():
                invalid_count += 1
                warnings.append("Encountered an evidence record with an empty evidence_id.")
                continue
            valid_items.append(item)

            if item.source_type == SourceType.COMMUNITY_REPORTED:
                community_count += 1
            elif item.source_type == SourceType.AI_INFERRED:
                ai_count += 1
            elif item.source_type == SourceType.FIELD_VERIFIED:
                field_count += 1
            elif item.source_type == SourceType.ADMIN_REVIEWED:
                admin_count += 1

            if not item.condition_labels:
                missing_info.append(f"Evidence '{item.evidence_id}' has no condition_labels.")
            if item.observed_at is None:
                missing_info.append(f"Evidence '{item.evidence_id}' is missing observed_at timestamp.")

        if not valid_items:
            return self._error_result(
                request.road_segment_id,
                code="invalid_evidence_records",
                message=f"All {invalid_count} evidence record(s) were invalid (empty evidence_id).",
            )

        # --- 2. Flag likely duplicate submissions (non-destructive) ---
        seen_fingerprints: set[str] = set()
        seen_report_sources: set[tuple[str, SourceType]] = set()
        seen_signatures: set[tuple[SourceType, tuple[str, ...], str | None]] = set()
        independent_items: list[EvidenceItem] = []

        for item in valid_items:
            is_dup = False
            if item.content_fingerprint:
                if item.content_fingerprint in seen_fingerprints:
                    is_dup = True
                else:
                    seen_fingerprints.add(item.content_fingerprint)

            if not is_dup and item.report_id:
                key = (item.report_id, item.source_type)
                if key in seen_report_sources:
                    is_dup = True
                else:
                    seen_report_sources.add(key)

            if not is_dup and item.observed_at is not None and item.condition_labels:
                label_sig = tuple(sorted(c.value for c in item.condition_labels))
                ts_sig = _normalize_dt(item.observed_at).isoformat()
                sig = (item.source_type, label_sig, ts_sig)
                if sig in seen_signatures:
                    is_dup = True
                else:
                    seen_signatures.add(sig)

            if is_dup:
                duplicate_ids.append(item.evidence_id)
            else:
                independent_items.append(item)

        if duplicate_ids:
            reasons.append(
                f"Flagged {len(duplicate_ids)} possible duplicate record(s); "
                "not counted as independent confirmation."
            )
            warnings.append(
                "Original duplicate records are preserved for audit, not deleted."
            )

        # --- 3. Freshness assessment (never invent missing timestamps) ---
        best_age_hours: float | None = None
        future_timestamp_seen = False

        for item in independent_items:
            if item.observed_at is None:
                continue
            age = (ref_time - _normalize_dt(item.observed_at)).total_seconds() / 3600.0
            if age < 0:
                future_timestamp_seen = True
                warnings.append(
                    f"Evidence '{item.evidence_id}' has a future timestamp relative to reference_time."
                )
                continue
            if best_age_hours is None or age < best_age_hours:
                best_age_hours = age

        if best_age_hours is None:
            freshness = EvidenceFreshness.UNKNOWN
            reasons.append("No valid timestamp available to estimate evidence freshness.")
        else:
            freshness = _classify_freshness(
                best_age_hours,
                fresh_hours=self._fresh_hours,
                aging_hours=self._aging_hours,
            )
            reasons.append(
                f"Newest independent evidence age is {best_age_hours:.1f}h -> freshness '{freshness.value}'."
            )

        # --- 4. Conflict detection (preserve disagreements) ---
        has_normal = False
        has_hazard = False
        ai_hazards: set[RoadConditionLabel] = set()
        human_hazards: set[RoadConditionLabel] = set()
        severities_seen: set[SeverityLevel] = set()

        for item in independent_items:
            labels = set(item.condition_labels)
            if RoadConditionLabel.NORMAL in labels:
                has_normal = True
            item_hazards = labels & _HAZARD_LABELS
            if item_hazards:
                has_hazard = True
                if item.source_type == SourceType.AI_INFERRED:
                    ai_hazards |= item_hazards
                elif item.source_type in (
                    SourceType.COMMUNITY_REPORTED,
                    SourceType.FIELD_VERIFIED,
                    SourceType.ADMIN_REVIEWED,
                ):
                    human_hazards |= item_hazards

            if item.severity != SeverityLevel.UNKNOWN:
                severities_seen.add(item.severity)

        if has_normal and has_hazard:
            conflict_details.append(
                "One or more reports indicate a normal/clear road while other evidence indicates a hazard."
            )

        if ai_hazards and human_hazards and ai_hazards.isdisjoint(human_hazards):
            ai_names = ", ".join(sorted(c.value for c in ai_hazards))
            human_names = ", ".join(sorted(c.value for c in human_hazards))
            conflict_details.append(
                f"AI-inferred condition(s) ({ai_names}) disagree with human-reported/verified condition(s) ({human_names})."
            )

        if (
            severities_seen & {SeverityLevel.NONE, SeverityLevel.LOW}
            and severities_seen & {SeverityLevel.HIGH, SeverityLevel.CRITICAL}
        ):
            conflict_details.append(
                "Reports disagree significantly on severity (low/none vs high/critical)."
            )

        has_conflict = len(conflict_details) > 0
        if has_conflict:
            warnings.append("Conflicting evidence preserved; segment flagged for human review.")

        # --- 5. Verification status (AI NEVER counts as field verification) ---
        if field_count > 0:
            verification_status = "field_verified"
            is_verified = True
        elif admin_count > 0:
            verification_status = "admin_reviewed"
            is_verified = False
            reasons.append("Administrator-reviewed evidence exists, but field verification is absent.")
        else:
            verification_status = "unverified"
            is_verified = False
            if ai_count > 0 and community_count == 0:
                reasons.append("Only AI-inferred evidence exists; AI predictions are not field verification.")

        # --- 6. Transparent qualitative evidence quality ---
        has_incomplete = any(not item.condition_labels for item in independent_items)
        if freshness == EvidenceFreshness.UNKNOWN or future_timestamp_seen:
            quality = "unknown" if not is_verified else "low"
        elif has_conflict or freshness == EvidenceFreshness.STALE or invalid_count > 0:
            quality = "low"
        elif has_incomplete or (ai_count > 0 and community_count == 0 and not is_verified and admin_count == 0):
            quality = "low"
        elif is_verified and freshness == EvidenceFreshness.FRESH:
            quality = "high"
        else:
            quality = "moderate"

        review_recommended = (
            has_conflict
            or quality in ("low", "unknown")
            or freshness in (EvidenceFreshness.STALE, EvidenceFreshness.UNKNOWN)
            or not is_verified
        )

        if quality == "high":
            status = ProcessingStatus.SUCCESS
            uncertainty_level = UncertaintyLevel.LOW
            summary = "Fresh field-verified evidence with no detected conflicts."
        elif quality == "moderate":
            status = ProcessingStatus.SUCCESS
            uncertainty_level = UncertaintyLevel.MEDIUM
            summary = "Reasonably recent evidence without conflicts, though field verification may still help."
        else:
            status = ProcessingStatus.UNCERTAIN
            uncertainty_level = UncertaintyLevel.HIGH
            summary = "Evidence is stale, incomplete, conflicting, unverified, or missing timestamps."

        return EvidenceAssessmentResult(
            road_segment_id=request.road_segment_id,
            status=status,
            source_type=SourceType.SYSTEM_DERIVED,
            freshness=freshness,
            evidence_quality=quality,
            confidence=None,  # Avoid presenting unvalidated combined numerical scores
            verification_status=verification_status,
            is_verified=is_verified,
            community_report_count=community_count,
            ai_inferred_count=ai_count,
            field_verified_count=field_count,
            admin_reviewed_count=admin_count,
            duplicate_count=len(duplicate_ids),
            has_possible_duplicates=len(duplicate_ids) > 0,
            duplicate_evidence_ids=duplicate_ids,
            independent_source_count=len(independent_items),
            has_conflict=has_conflict,
            conflict_details=conflict_details,
            missing_information=missing_info,
            review_recommended=review_recommended,
            reasons=reasons,
            warnings=warnings,
            uncertainty=UncertaintyInfo(
                level=uncertainty_level,
                summary=summary,
                requires_human_review=review_recommended,
            ),
        )

    def _error_result(
        self,
        road_segment_id: str,
        *,
        code: str,
        message: str,
    ) -> EvidenceAssessmentResult:
        return EvidenceAssessmentResult(
            road_segment_id=road_segment_id,
            status=ProcessingStatus.FAILED,
            source_type=SourceType.SYSTEM_DERIVED,
            freshness=EvidenceFreshness.UNKNOWN,
            evidence_quality="unknown",
            verification_status="unverified",
            is_verified=False,
            review_recommended=True,
            warnings=[EVIDENCE_DISCLAIMER],
            uncertainty=UncertaintyInfo(
                level=UncertaintyLevel.HIGH,
                summary="Evidence could not be evaluated due to invalid input.",
                requires_human_review=True,
            ),
            errors=[
                IntelligenceError(
                    code=code,
                    message=message,
                    module="evidence",
                    recoverable=True,
                )
            ],
        )
