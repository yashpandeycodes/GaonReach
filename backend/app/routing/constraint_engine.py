"""Hard constraint evaluator classifying road segments per vehicle and policy."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Collection, Mapping

from .constants import RoadCondition
from .routing_policy import RoutingPolicy
from .suitability_adapter import NormalizedSuitability
from .vehicle_profiles import VehicleProfile


class ConstraintClassification(StrEnum):
    ELIGIBLE = "eligible"
    ELIGIBLE_WITH_CAUTION = "eligible_with_caution"
    EXCLUDED = "excluded"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"


class ReasonCode(StrEnum):
    ROAD_CLOSED = "ROAD_CLOSED"
    VEHICLE_RESTRICTED = "VEHICLE_RESTRICTED"
    INSUFFICIENT_WIDTH = "INSUFFICIENT_WIDTH"
    OBSTRUCTION_REPORTED = "OBSTRUCTION_REPORTED"
    UNSUITABLE_SURFACE = "UNSUITABLE_SURFACE"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    STALE_EVIDENCE = "STALE_EVIDENCE"
    CONFLICTING_EVIDENCE = "CONFLICTING_EVIDENCE"
    INVALID_DIRECTION = "INVALID_DIRECTION"
    SCENARIO_RESTRICTION = "SCENARIO_RESTRICTION"


@dataclass(frozen=True)
class SegmentConstraintDecision:
    """Deterministic constraint evaluation outcome for a physical road segment."""

    segment_id: str
    classification: ConstraintClassification
    is_traversable: bool
    reason_codes: tuple[ReasonCode, ...]
    explanations: tuple[str, ...]
    uncertainty_flags: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "segment_id": self.segment_id,
            "classification": self.classification.value,
            "is_traversable": self.is_traversable,
            "reason_codes": [c.value for c in self.reason_codes],
            "explanations": list(self.explanations),
            "uncertainty_flags": list(self.uncertainty_flags),
        }


def evaluate_segment_constraint(
    segment: Mapping[str, Any],
    *,
    profile: VehicleProfile,
    policy: RoutingPolicy,
    assessment: NormalizedSuitability | None = None,
    explicit_closures: Collection[str] = (),
    scenario_overrides: Mapping[str, Mapping[str, Any]] | None = None,
) -> SegmentConstraintDecision:
    """Evaluate whether ``segment`` is eligible, cautioned, or excluded."""
    seg_id = str(segment["segment_id"])
    reasons: list[ReasonCode] = []
    explanations: list[str] = []
    uncertainty_flags: list[str] = []

    scenario_entry = (scenario_overrides or {}).get(seg_id)
    is_scenario_closed = bool(scenario_entry and scenario_entry.get("closed"))
    is_explicit_closed = seg_id in explicit_closures
    is_confirmed_closed = bool(segment.get("is_closed_confirmed", False))

    if is_scenario_closed:
        reasons.append(ReasonCode.SCENARIO_RESTRICTION)
        explanations.append(
            str(
                scenario_entry.get("reason")
                or f"Segment {seg_id} is closed under the active simulation scenario."
            )
        )
    if is_explicit_closed or is_confirmed_closed:
        reasons.append(ReasonCode.ROAD_CLOSED)
        explanations.append(f"Segment {seg_id} is closed.")

    # Under SHORTEST_DISTANCE, only closures (and graph directionality) apply.
    if policy == RoutingPolicy.SHORTEST_DISTANCE:
        if reasons:
            return SegmentConstraintDecision(
                segment_id=seg_id,
                classification=ConstraintClassification.EXCLUDED,
                is_traversable=False,
                reason_codes=tuple(reasons),
                explanations=tuple(explanations),
                uncertainty_flags=(),
            )
        return SegmentConstraintDecision(
            segment_id=seg_id,
            classification=ConstraintClassification.ELIGIBLE,
            is_traversable=True,
            reason_codes=(),
            explanations=(),
            uncertainty_flags=(),
        )

    # Physical width check
    width_m = segment.get("width_m")
    if width_m is None:
        uncertainty_flags.append(f"missing_width:{seg_id}")
        if policy == RoutingPolicy.EVIDENCE_STRICT:
            reasons.append(ReasonCode.INSUFFICIENT_EVIDENCE)
            explanations.append(
                f"Segment {seg_id} has unknown road width (rejected under evidence_strict)."
            )
    elif float(width_m) < profile.required_clearance_width_m:
        reasons.append(ReasonCode.INSUFFICIENT_WIDTH)
        explanations.append(
            f"Segment {seg_id} width ({float(width_m):.1f} m) is below configured "
            f"{profile.vehicle_category.value} demonstration clearance "
            f"({profile.required_clearance_width_m:.1f} m)."
        )

    # Surface compatibility check
    surface = segment.get("surface")
    if surface is None:
        uncertainty_flags.append(f"missing_surface:{seg_id}")
    elif (
        profile.supported_surface_categories
        and str(surface).lower() not in profile.supported_surface_categories
    ):
        reasons.append(ReasonCode.UNSUITABLE_SURFACE)
        explanations.append(
            f"Segment {seg_id} surface '{surface}' is not supported by "
            f"{profile.vehicle_category.value} profile."
        )

    # Effective condition check (scenario -> suitability -> segment)
    eff_condition = str(segment.get("condition") or "unknown").lower()
    if assessment and assessment.condition != RoadCondition.UNKNOWN:
        eff_condition = assessment.condition.value
    if scenario_entry and scenario_entry.get("condition"):
        eff_condition = str(scenario_entry["condition"]).lower()

    if eff_condition == RoadCondition.OBSTRUCTION.value:
        reasons.append(ReasonCode.OBSTRUCTION_REPORTED)
        explanations.append(
            f"Segment {seg_id} has a reported physical obstruction."
        )
    elif eff_condition == RoadCondition.UNKNOWN.value:
        uncertainty_flags.append(f"unknown_condition:{seg_id}")
        if policy == RoutingPolicy.EVIDENCE_STRICT:
            reasons.append(ReasonCode.INSUFFICIENT_EVIDENCE)
            explanations.append(
                f"Segment {seg_id} lacks current condition evidence (rejected under evidence_strict)."
            )

    # Suitability assessment checks
    if assessment is None:
        uncertainty_flags.append(f"missing_suitability_assessment:{seg_id}")
    else:
        if assessment.status in {"unsuitable", "restricted"}:
            reasons.append(ReasonCode.VEHICLE_RESTRICTED)
            reason_detail = (
                "; ".join(assessment.reasons)
                if assessment.reasons
                else f"Suitability status is '{assessment.status}'."
            )
            explanations.append(f"Segment {seg_id}: {reason_detail}")
        elif assessment.status == "unknown":
            uncertainty_flags.append(f"unknown_suitability:{seg_id}")
            if policy == RoutingPolicy.EVIDENCE_STRICT:
                reasons.append(ReasonCode.INSUFFICIENT_EVIDENCE)
                explanations.append(
                    f"Segment {seg_id} suitability is unknown (rejected under evidence_strict)."
                )

        if assessment.freshness_status == "stale" or assessment.evidence_status == "stale":
            uncertainty_flags.append(f"stale_evidence:{seg_id}")
            if policy == RoutingPolicy.EVIDENCE_STRICT:
                reasons.append(ReasonCode.STALE_EVIDENCE)
                explanations.append(
                    f"Segment {seg_id} evidence is stale (rejected under evidence_strict)."
                )

        if assessment.has_conflict:
            uncertainty_flags.append(f"conflicting_evidence:{seg_id}")
            if policy == RoutingPolicy.EVIDENCE_STRICT:
                reasons.append(ReasonCode.CONFLICTING_EVIDENCE)
                explanations.append(
                    f"Segment {seg_id} has conflicting reports (rejected under evidence_strict)."
                )

    if reasons:
        is_only_evidence_failure = all(
            r
            in {
                ReasonCode.INSUFFICIENT_EVIDENCE,
                ReasonCode.STALE_EVIDENCE,
                ReasonCode.CONFLICTING_EVIDENCE,
            }
            for r in reasons
        )
        classification = (
            ConstraintClassification.INSUFFICIENT_EVIDENCE
            if is_only_evidence_failure
            else ConstraintClassification.EXCLUDED
        )
        return SegmentConstraintDecision(
            segment_id=seg_id,
            classification=classification,
            is_traversable=False,
            reason_codes=tuple(dict.fromkeys(reasons)),
            explanations=tuple(dict.fromkeys(explanations)),
            uncertainty_flags=tuple(dict.fromkeys(uncertainty_flags)),
        )

    has_caution = bool(
        uncertainty_flags
        or (assessment and assessment.status == "caution")
        or eff_condition
        in {
            RoadCondition.POTHOLES.value,
            RoadCondition.DAMAGED.value,
            RoadCondition.MUDDY.value,
            RoadCondition.WATERLOGGING.value,
        }
    )

    return SegmentConstraintDecision(
        segment_id=seg_id,
        classification=(
            ConstraintClassification.ELIGIBLE_WITH_CAUTION
            if has_caution
            else ConstraintClassification.ELIGIBLE
        ),
        is_traversable=True,
        reason_codes=(),
        explanations=(),
        uncertainty_flags=tuple(dict.fromkeys(uncertainty_flags)),
    )
