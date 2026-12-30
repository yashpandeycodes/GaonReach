"""Repeatable offline evaluation runner for Member 3 rule-based modules."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ..extraction import RuleBasedReportExtractor
from ..passability import RuleBasedPassabilityAssessor
from ..schemas import (
    EvidenceFreshness,
    ReportExtractionRequest,
    RoadConditionLabel,
    SeverityLevel,
    VehiclePassabilityRequest,
    VehicleType,
)
from .metrics import compute_multilabel_counts

SAMPLES_DIR = Path(__file__).resolve().parents[4] / "datasets" / "ai" / "samples"


def evaluate_extraction_fixtures(
    fixture_path: Path | None = None,
) -> dict[str, Any]:
    """Run RuleBasedReportExtractor on labelled synthetic JSON fixtures."""
    path = fixture_path or (SAMPLES_DIR / "extraction_eval.json")
    cases: list[dict[str, Any]] = json.loads(path.read_text(encoding="utf-8"))
    extractor = RuleBasedReportExtractor()

    cond_gold: list[set[str]] = []
    cond_pred: list[set[str]] = []
    lm_gold: list[set[str]] = []
    lm_pred: list[set[str]] = []
    severity_matches = 0
    mismatches: list[dict[str, Any]] = []

    for case in cases:
        res = extractor.extract(
            ReportExtractionRequest(report_id=case["id"], text=case["text"])
        )
        g_cond = set(case["expected_conditions"])
        p_cond = {c.value for c in res.condition_labels}
        g_lm = set(case["expected_landmarks"])
        p_lm = set(res.landmarks)

        cond_gold.append(g_cond)
        cond_pred.append(p_cond)
        lm_gold.append(g_lm)
        lm_pred.append(p_lm)

        sev_ok = res.severity.value == case["expected_severity"]
        if sev_ok:
            severity_matches += 1

        if g_cond != p_cond or g_lm != p_lm or not sev_ok:
            mismatches.append(
                {
                    "id": case["id"],
                    "expected_conditions": sorted(g_cond),
                    "predicted_conditions": sorted(p_cond),
                    "expected_landmarks": sorted(g_lm),
                    "predicted_landmarks": sorted(p_lm),
                    "expected_severity": case["expected_severity"],
                    "predicted_severity": res.severity.value,
                }
            )

    cond_counts = compute_multilabel_counts(cond_gold, cond_pred)
    lm_counts = compute_multilabel_counts(lm_gold, lm_pred)

    return {
        "total_cases": len(cases),
        "conditions": {
            "tp": cond_counts.tp,
            "fp": cond_counts.fp,
            "fn": cond_counts.fn,
            "precision": cond_counts.precision(),
            "recall": cond_counts.recall(),
            "f1": cond_counts.f1(),
        },
        "landmarks": {
            "tp": lm_counts.tp,
            "fp": lm_counts.fp,
            "fn": lm_counts.fn,
            "precision": lm_counts.precision(),
            "recall": lm_counts.recall(),
            "f1": lm_counts.f1(),
        },
        "severity_exact_matches": severity_matches,
        "severity_total": len(cases),
        "mismatches": mismatches,
    }


def evaluate_passability_fixtures(
    fixture_path: Path | None = None,
) -> dict[str, Any]:
    """Run RuleBasedPassabilityAssessor on hypothetical scenario fixtures."""
    path = fixture_path or (SAMPLES_DIR / "passability_eval.json")
    cases: list[dict[str, Any]] = json.loads(path.read_text(encoding="utf-8"))
    assessor = RuleBasedPassabilityAssessor()

    passed = 0
    failures: list[dict[str, Any]] = []

    for case in cases:
        req = VehiclePassabilityRequest(
            road_segment_id=case["road_segment_id"],
            vehicle_type=VehicleType(case["vehicle_type"]),
            observed_conditions=[RoadConditionLabel(c) for c in case.get("observed_conditions", [])],
            severity=SeverityLevel(case.get("severity", "unknown")),
            road_surface=case.get("road_surface"),
            road_width_meters=case.get("road_width_meters"),
            water_depth_cm=case.get("water_depth_cm"),
            has_obstruction=case.get("has_obstruction"),
            evidence_freshness=EvidenceFreshness(case.get("evidence_freshness", "unknown")),
            evidence_confidence=case.get("evidence_confidence"),
            has_field_verification=case.get("has_field_verification", False),
            has_conflicting_evidence=case.get("has_conflicting_evidence", False),
        )
        res = assessor.assess(req)
        expected = case["expected_passability"]
        if res.passability.value == expected:
            passed += 1
        else:
            failures.append(
                {
                    "id": case["id"],
                    "expected": expected,
                    "actual": res.passability.value,
                    "reasons": res.reasons,
                }
            )

    return {
        "total_cases": len(cases),
        "passed": passed,
        "failed": len(failures),
        "failures": failures,
    }
