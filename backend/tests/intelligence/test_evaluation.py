"""Tests for Phase 8 evaluation metrics and synthetic fixture runners."""

from app.intelligence.evaluation import (
    BinaryCounts,
    compute_multilabel_counts,
    evaluate_extraction_fixtures,
    evaluate_passability_fixtures,
)


def test_binary_counts_metrics_and_zero_division():
    counts = BinaryCounts(tp=3, fp=1, fn=2)
    assert counts.precision() == 0.75
    assert counts.recall() == 0.6
    f1 = counts.f1()
    assert f1 is not None and abs(f1 - (2 * 0.75 * 0.6 / 1.35)) < 1e-9

    empty = BinaryCounts(tp=0, fp=0, fn=0)
    assert empty.precision() is None
    assert empty.recall() is None
    assert empty.f1() is None


def test_multilabel_counts_computation():
    counts = compute_multilabel_counts(
        [{"a", "b"}, {"c"}],
        [{"a", "d"}, {"c"}],
    )
    assert counts == BinaryCounts(tp=2, fp=1, fn=1)


def test_extraction_fixtures_run_and_report_metrics():
    report = evaluate_extraction_fixtures()
    assert report["total_cases"] == 10
    assert report["conditions"]["precision"] is not None
    assert report["conditions"]["recall"] is not None
    assert report["conditions"]["f1"] is not None


def test_passability_hypothetical_fixtures_all_pass():
    report = evaluate_passability_fixtures()
    assert report["total_cases"] == 8
    assert report["failed"] == 0, f"Unexpected failures: {report['failures']}"
