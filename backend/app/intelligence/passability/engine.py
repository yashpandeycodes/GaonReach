"""Explainable rule-based vehicle-specific passability engine.

Core safety rule:
Unknown, missing, stale, or conflicting information must NEVER be silently
treated as safe or produce a 'suitable' result.
"""

from __future__ import annotations

from typing import Any

from ..interfaces import PassabilityAssessor
from ..schemas import (
    EvidenceFreshness,
    IntelligenceError,
    PassabilityStatus,
    ProcessingStatus,
    RoadConditionLabel,
    SeverityLevel,
    SourceType,
    UncertaintyInfo,
    UncertaintyLevel,
    VehiclePassabilityRequest,
    VehiclePassabilityResult,
    VehicleType,
)
from .profiles import DEFAULT_VEHICLE_PROFILES, VehicleProfile

PASSABILITY_DISCLAIMER = (
    "Assessment is informational only and does not guarantee safe passage. "
    "Verify critical emergency routes with local authorities or field checks."
)

_RANK: dict[PassabilityStatus, int] = {
    PassabilityStatus.SUITABLE: 0,
    PassabilityStatus.UNKNOWN: 1,
    PassabilityStatus.RESTRICTED: 2,
    PassabilityStatus.UNSUITABLE: 3,
}


def _worst(a: PassabilityStatus, b: PassabilityStatus) -> PassabilityStatus:
    """Return the more cautious (restrictive) passability status."""
    return a if _RANK[a] >= _RANK[b] else b


class RuleBasedPassabilityAssessor(PassabilityAssessor):
    """Evaluates road-segment suitability for a single vehicle type."""

    def __init__(
        self,
        *,
        profiles: dict[VehicleType, VehicleProfile] | None = None,
        min_confidence_for_suitable: float = 0.60,
        stale_after_hours: float = 24.0,
    ) -> None:
        self._profiles = profiles if profiles is not None else DEFAULT_VEHICLE_PROFILES
        self._min_confidence = min_confidence_for_suitable
        self._stale_after_hours = stale_after_hours

    def assess(self, request: VehiclePassabilityRequest) -> VehiclePassabilityResult:
        if not request.road_segment_id.strip():
            return self._error_result(
                request,
                code="missing_road_segment_id",
                message="road_segment_id cannot be empty.",
            )

        profile = self._profiles.get(request.vehicle_type)
        if profile is None:
            return self._error_result(
                request,
                code="missing_vehicle_profile",
                message=f"No passability profile configured for vehicle type '{request.vehicle_type.value}'.",
            )

        reasons: list[str] = []
        evidence_used: list[str] = []
        missing_info: list[str] = []
        warnings: list[str] = [PASSABILITY_DISCLAIMER]
        decision = PassabilityStatus.SUITABLE

        # --- 1. Record evidence provenance separately from the decision ---
        if request.evidence_sources:
            src_names = ", ".join(sorted({s.value for s in request.evidence_sources}))
            evidence_used.append(f"Evidence sources: {src_names}.")
        if request.has_field_verification:
            evidence_used.append("Field verification is present.")
        else:
            missing_info.append("Field verification is not available.")

        if request.observed_conditions:
            cond_names = ", ".join(c.value for c in request.observed_conditions)
            evidence_used.append(f"Observed/reported conditions: {cond_names}.")
        else:
            missing_info.append("No road condition observations provided.")

        if request.road_surface:
            evidence_used.append(f"Road surface: {request.road_surface}.")
        else:
            missing_info.append("Road surface type is unknown.")

        if request.road_width_meters is not None:
            evidence_used.append(f"Road width: {request.road_width_meters:.2f} m.")
        else:
            missing_info.append("Road width is unknown.")

        if request.water_depth_cm is not None:
            evidence_used.append(f"Reported water depth: {request.water_depth_cm:.1f} cm.")

        if request.report_age_hours is not None:
            evidence_used.append(f"Latest report age: {request.report_age_hours:.1f} hours.")
        elif request.evidence_freshness == EvidenceFreshness.UNKNOWN:
            missing_info.append("Report age/freshness is unknown.")

        conditions = set(request.observed_conditions)
        severity = request.severity

        # --- 2. Obstruction rules ---
        if request.has_obstruction is True:
            decision = _worst(decision, PassabilityStatus.UNSUITABLE)
            reasons.append("Road has a reported obstruction.")
        elif RoadConditionLabel.OBSTRUCTION in conditions:
            if severity in (SeverityLevel.HIGH, SeverityLevel.CRITICAL):
                decision = _worst(decision, PassabilityStatus.UNSUITABLE)
                reasons.append(f"Obstruction reported with '{severity.value}' severity.")
            else:
                decision = _worst(decision, PassabilityStatus.RESTRICTED)
                reasons.append("Obstruction reported; severity requires caution or verification.")

        # --- 3. Erosion rules ---
        if RoadConditionLabel.EROSION in conditions:
            if severity in (SeverityLevel.HIGH, SeverityLevel.CRITICAL):
                decision = _worst(decision, PassabilityStatus.UNSUITABLE)
                reasons.append(f"Road erosion reported with '{severity.value}' severity.")
            else:
                decision = _worst(decision, PassabilityStatus.RESTRICTED)
                reasons.append("Road erosion reported; edge stability is uncertain.")

        # --- 4. Waterlogging rules ---
        if request.water_depth_cm is not None and profile.max_water_depth_cm is not None:
            if request.water_depth_cm > profile.max_water_depth_cm:
                decision = _worst(decision, PassabilityStatus.UNSUITABLE)
                reasons.append(
                    f"Water depth ({request.water_depth_cm:.1f} cm) exceeds configurable threshold "
                    f"({profile.max_water_depth_cm:.1f} cm) for {profile.label}."
                )
            elif request.water_depth_cm >= 0.6 * profile.max_water_depth_cm:
                decision = _worst(decision, PassabilityStatus.RESTRICTED)
                reasons.append(
                    f"Water depth ({request.water_depth_cm:.1f} cm) approaches configurable threshold "
                    f"({profile.max_water_depth_cm:.1f} cm) for {profile.label}."
                )
        elif RoadConditionLabel.WATERLOGGING in conditions:
            missing_info.append("Water depth is unknown.")
            if severity in (SeverityLevel.HIGH, SeverityLevel.CRITICAL):
                decision = _worst(decision, PassabilityStatus.UNSUITABLE)
                reasons.append(f"Waterlogging reported with '{severity.value}' severity and unknown depth.")
            else:
                decision = _worst(decision, PassabilityStatus.RESTRICTED)
                reasons.append("Waterlogging reported with unknown depth; hidden hazards cannot be ruled out.")

        # --- 5. Road width rules ---
        if request.road_width_meters is not None and profile.min_width_meters is not None:
            if request.road_width_meters < profile.min_width_meters:
                decision = _worst(decision, PassabilityStatus.UNSUITABLE)
                reasons.append(
                    f"Road width ({request.road_width_meters:.2f} m) is below configurable minimum "
                    f"({profile.min_width_meters:.2f} m) for {profile.label}."
                )
            elif request.road_width_meters < profile.min_width_meters + profile.width_margin_meters:
                decision = _worst(decision, PassabilityStatus.RESTRICTED)
                reasons.append(
                    f"Road width ({request.road_width_meters:.2f} m) leaves limited clearance for {profile.label}."
                )
        elif profile.requires_known_width_for_suitable:
            decision = _worst(decision, PassabilityStatus.UNKNOWN)
            reasons.append(
                f"Road width is unknown; cannot mark segment suitable for {profile.label}."
            )

        # --- 6. Mud rules ---
        if RoadConditionLabel.MUD in conditions:
            if profile.mud_sensitivity == "high" and severity in (SeverityLevel.HIGH, SeverityLevel.CRITICAL):
                decision = _worst(decision, PassabilityStatus.UNSUITABLE)
                reasons.append(f"Heavy mud poses high risk for {profile.label}.")
            else:
                decision = _worst(decision, PassabilityStatus.RESTRICTED)
                reasons.append(f"Muddy surface reported; reduced traction possible for {profile.label}.")

        # --- 7. Potholes / damaged surface rules ---
        if conditions & {RoadConditionLabel.POTHOLE, RoadConditionLabel.DAMAGED_SURFACE}:
            if severity == SeverityLevel.CRITICAL:
                decision = _worst(decision, PassabilityStatus.UNSUITABLE)
                reasons.append("Critical surface damage reported.")
            elif severity in (SeverityLevel.MODERATE, SeverityLevel.HIGH) or profile.pothole_sensitivity == "high":
                decision = _worst(decision, PassabilityStatus.RESTRICTED)
                reasons.append(f"Potholes or damaged surface reported; caution advised for {profile.label}.")

        # --- 8. Unpaved & narrow passage rules ---
        if RoadConditionLabel.UNPAVED in conditions and not profile.allows_unpaved:
            decision = _worst(decision, PassabilityStatus.RESTRICTED)
            reasons.append(f"Unpaved road may restrict {profile.label}, especially in wet conditions.")

        if RoadConditionLabel.NARROW_PASSAGE in conditions:
            if severity in (SeverityLevel.HIGH, SeverityLevel.CRITICAL) and profile.requires_known_width_for_suitable:
                decision = _worst(decision, PassabilityStatus.UNSUITABLE)
                reasons.append(f"Severely narrow passage reported for {profile.label}.")
            else:
                decision = _worst(decision, PassabilityStatus.RESTRICTED)
                reasons.append(f"Narrow passage reported; clearance should be verified for {profile.label}.")

        # --- 9. Uncertainty, conflict, staleness, and missing normal observation guards ---
        is_stale = (
            request.evidence_freshness == EvidenceFreshness.STALE
            or (
                request.report_age_hours is not None
                and request.report_age_hours > self._stale_after_hours
            )
        )
        if is_stale:
            decision = _worst(decision, PassabilityStatus.UNKNOWN)
            reasons.append("Evidence is stale; current road condition must be re-verified.")
            warnings.append("Stale report cannot justify marking a road as suitable.")

        if request.has_conflicting_evidence:
            decision = _worst(decision, PassabilityStatus.UNKNOWN)
            reasons.append("Conflicting evidence exists for this road segment.")
            warnings.append("Conflicting reports must be resolved before relying on this segment.")

        if not conditions or conditions & {RoadConditionLabel.UNKNOWN, RoadConditionLabel.UNCERTAIN}:
            decision = _worst(decision, PassabilityStatus.UNKNOWN)
            reasons.append("Road condition evidence is missing or uncertain.")

        if (
            decision == PassabilityStatus.SUITABLE
            and not request.has_field_verification
            and (
                request.evidence_confidence is None
                or request.evidence_confidence < self._min_confidence
            )
        ):
            decision = PassabilityStatus.UNKNOWN
            reasons.append(
                "Evidence confidence is missing or below threshold without field verification."
            )

        if decision == PassabilityStatus.SUITABLE and RoadConditionLabel.NORMAL not in conditions:
            decision = PassabilityStatus.UNKNOWN
            reasons.append("No explicit normal-road observation is available; absence of alerts does not prove safety.")

        if decision == PassabilityStatus.SUITABLE:
            reasons.append(
                f"Available evidence shows normal conditions meeting configurable thresholds for {profile.label}."
            )

        # --- 10. Status and uncertainty band ---
        if decision == PassabilityStatus.SUITABLE:
            status = ProcessingStatus.SUCCESS
            uncertainty_level = UncertaintyLevel.LOW if request.has_field_verification else UncertaintyLevel.MEDIUM
            summary = "Evidence suggests normal passage conditions, though real-world verification still applies."
        elif decision == PassabilityStatus.UNKNOWN:
            status = ProcessingStatus.UNCERTAIN
            uncertainty_level = UncertaintyLevel.HIGH
            summary = "Insufficient, stale, or conflicting evidence to assess passability reliably."
        else:
            status = ProcessingStatus.SUCCESS
            uncertainty_level = UncertaintyLevel.MEDIUM
            summary = f"Assessment is '{decision.value}' based on available evidence and configurable rules."

        return VehiclePassabilityResult(
            road_segment_id=request.road_segment_id,
            vehicle_type=request.vehicle_type,
            status=status,
            passability=decision,
            source_type=SourceType.SYSTEM_DERIVED,
            profile_name=profile.label,
            confidence=request.evidence_confidence,
            reasons=reasons,
            evidence_used=evidence_used,
            missing_information=missing_info,
            warnings=warnings,
            uncertainty=UncertaintyInfo(
                level=uncertainty_level,
                summary=summary,
                requires_human_review=(decision != PassabilityStatus.SUITABLE or not request.has_field_verification),
            ),
        )

    def _error_result(
        self,
        request: VehiclePassabilityRequest,
        *,
        code: str,
        message: str,
    ) -> VehiclePassabilityResult:
        return VehiclePassabilityResult(
            road_segment_id=request.road_segment_id,
            vehicle_type=request.vehicle_type,
            status=ProcessingStatus.FAILED,
            passability=PassabilityStatus.UNKNOWN,
            source_type=SourceType.SYSTEM_DERIVED,
            warnings=[PASSABILITY_DISCLAIMER],
            uncertainty=UncertaintyInfo(
                level=UncertaintyLevel.HIGH,
                summary="Passability could not be evaluated due to invalid input.",
                requires_human_review=True,
            ),
            errors=[
                IntelligenceError(
                    code=code,
                    message=message,
                    module="passability",
                    recoverable=True,
                )
            ],
        )


def export_segment_suitability(result: VehiclePassabilityResult) -> dict[str, Any]:
    """Export a stable dictionary for Member 4's routing module.

    Contains NO routing/graph logic. Field names should be confirmed with
    Member 2 and Member 4 during integration.
    """
    return {
        "road_segment_id": result.road_segment_id,
        "vehicle_type": result.vehicle_type.value,
        "passability": result.passability.value,
        "status": result.status.value,
        "confidence": result.confidence,
        "reasons": list(result.reasons),
        "warnings": list(result.warnings),
        "requires_human_review": result.uncertainty.requires_human_review,
        "assessed_at": result.timestamp.isoformat(),
    }
