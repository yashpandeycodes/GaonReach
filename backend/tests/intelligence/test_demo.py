"""Smoke test for the Phase 9 offline demonstration runner."""

from app.intelligence.demo import run_demo


def test_offline_demo_runs_end_to_end():
    output = run_demo()
    assert "SYNTHETIC" in output["notice"]

    combined = output["combined_intelligence_result"]
    assert combined["report_id"] == "demo-rpt-001"
    assert combined["image_analysis"] is not None
    assert combined["speech_transcription"] is not None
    assert combined["report_extraction"] is not None
    assert combined["evidence_assessment"] is not None
    assert len(combined["passability_assessments"]) == 3
    assert combined["uncertainty"]["requires_human_review"] is True

    routing_exports = output["member_4_routing_exports"]
    assert len(routing_exports) == 3
    assert {e["vehicle_type"] for e in routing_exports} == {
        "two_wheeler",
        "ambulance",
        "tractor",
    }
    for exp in routing_exports:
        assert exp["segment_id"] == "hyp-seg-school-01"
        assert exp["suitability"] in {"passable", "caution", "impassable", "unknown"}
