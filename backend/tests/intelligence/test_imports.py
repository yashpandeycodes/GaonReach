"""Basic import tests for GaonReach intelligence packages and submodules."""

import importlib


def test_import_root_package():
    module = importlib.import_module("app.intelligence")
    assert hasattr(module, "CombinedIntelligenceResult")
    assert hasattr(module, "VisionAnalyzer")
    assert hasattr(module, "SpeechTranscriber")
    assert hasattr(module, "ReportExtractor")
    assert hasattr(module, "PassabilityAssessor")
    assert hasattr(module, "EvidenceEvaluator")
    assert hasattr(module, "IntelligencePipeline")


def test_import_submodules():
    submodules = [
        "app.intelligence.schemas",
        "app.intelligence.interfaces",
        "app.intelligence.vision",
        "app.intelligence.speech",
        "app.intelligence.extraction",
        "app.intelligence.passability",
        "app.intelligence.evidence",
        "app.intelligence.evaluation",
    ]
    for name in submodules:
        mod = importlib.import_module(name)
        assert mod is not None
