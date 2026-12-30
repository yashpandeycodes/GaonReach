"""Unit tests for the GaonReach computer vision module (Phase 2).

All tests use temporary dummy image files and mock providers so no API key,
internet connection, or paid service is required.
"""

from pathlib import Path
from typing import Any

from app.intelligence.schemas import (
    ImageAnalysisRequest,
    ProcessingStatus,
    RoadConditionLabel,
    SeverityLevel,
    SourceType,
    UncertaintyLevel,
)
from app.intelligence.vision import (
    GeminiVisionProvider,
    RoadVisionAnalyzer,
    ValidatedImage,
    VisionProvider,
    VisionProviderError,
)

# Minimal valid file headers (magic bytes) for testing validation cleanly.
MINIMAL_JPEG = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x01\x00H\x00H\x00\x00\xff\xd9"
MINIMAL_PNG = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde"


class FakeVisionProvider(VisionProvider):
    """Test double returning canned responses or raising errors."""

    def __init__(self, response: dict[str, Any] | None = None, error: Exception | None = None) -> None:
        self._response = response or {}
        self._error = error

    @property
    def model_name(self) -> str:
        return "mock-vision-v1"

    def analyze_image(self, image: ValidatedImage, prompt: str) -> dict[str, Any]:
        if self._error is not None:
            raise self._error
        return self._response


def _write_image(tmp_path: Path, name: str, content: bytes) -> Path:
    path = tmp_path / name
    path.write_bytes(content)
    return path


def test_valid_image_returns_structured_success(tmp_path: Path):
    img = _write_image(tmp_path, "road_waterlogged.jpg", MINIMAL_JPEG)
    provider = FakeVisionProvider(
        response={
            "conditions": [
                {
                    "label": "waterlogging",
                    "confidence": 0.88,
                    "severity": "moderate",
                    "notes": "Standing water visible across part of the lane.",
                }
            ],
            "primary_condition": "waterlogging",
            "overall_severity": "moderate",
            "confidence": 0.88,
            "explanation": "Standing water covers a visible section of the road surface.",
            "warnings": ["Water depth cannot be measured from a single photograph."],
            "is_road_image": True,
        }
    )
    analyzer = RoadVisionAnalyzer(provider=provider)
    result = analyzer.analyze(ImageAnalysisRequest(report_id="rpt-100", image_path=str(img)))

    assert result.status == ProcessingStatus.SUCCESS
    assert result.source_type == SourceType.AI_INFERRED
    assert result.primary_condition == RoadConditionLabel.WATERLOGGING
    assert result.overall_severity == SeverityLevel.MODERATE
    assert result.confidence == 0.88
    assert result.model_name == "mock-vision-v1"
    assert result.uncertainty.requires_human_review is True
    assert any("cannot guarantee safe passage" in w for w in result.warnings)
    assert len(result.errors) == 0


def test_unsupported_file_type_fails_cleanly(tmp_path: Path):
    bad_file = _write_image(tmp_path, "notes.txt", b"not an image")
    analyzer = RoadVisionAnalyzer(provider=FakeVisionProvider())
    result = analyzer.analyze(ImageAnalysisRequest(report_id="rpt-101", image_path=str(bad_file)))

    assert result.status == ProcessingStatus.FAILED
    assert result.primary_condition == RoadConditionLabel.UNKNOWN
    assert result.errors[0].code == "unsupported_file_type"


def test_missing_image_fails_cleanly(tmp_path: Path):
    missing = tmp_path / "does_not_exist.jpg"
    analyzer = RoadVisionAnalyzer(provider=FakeVisionProvider())
    result = analyzer.analyze(ImageAnalysisRequest(report_id="rpt-102", image_path=str(missing)))

    assert result.status == ProcessingStatus.FAILED
    assert result.errors[0].code == "image_not_found"


def test_missing_image_path_input_fails_cleanly():
    analyzer = RoadVisionAnalyzer(provider=FakeVisionProvider())
    result = analyzer.analyze(ImageAnalysisRequest(report_id="rpt-103"))

    assert result.status == ProcessingStatus.FAILED
    assert result.errors[0].code == "missing_image_input"


def test_image_url_only_reports_not_implemented():
    analyzer = RoadVisionAnalyzer(provider=FakeVisionProvider())
    result = analyzer.analyze(
        ImageAnalysisRequest(report_id="rpt-104", image_url="https://example.com/road.jpg")
    )

    assert result.status == ProcessingStatus.NOT_IMPLEMENTED
    assert result.errors[0].code == "image_url_not_supported"


def test_corrupted_and_empty_images_fail_cleanly(tmp_path: Path):
    empty_img = _write_image(tmp_path, "empty.jpg", b"")
    corrupt_img = _write_image(tmp_path, "corrupt.jpg", b"this is actually plain text")
    mismatched_img = _write_image(tmp_path, "wrong_ext.png", MINIMAL_JPEG)

    analyzer = RoadVisionAnalyzer(provider=FakeVisionProvider())

    res_empty = analyzer.analyze(ImageAnalysisRequest(report_id="rpt-105a", image_path=str(empty_img)))
    res_corrupt = analyzer.analyze(ImageAnalysisRequest(report_id="rpt-105b", image_path=str(corrupt_img)))
    res_mismatch = analyzer.analyze(ImageAnalysisRequest(report_id="rpt-105c", image_path=str(mismatched_img)))

    assert res_empty.status == ProcessingStatus.FAILED
    assert res_empty.errors[0].code == "empty_image"
    assert res_corrupt.status == ProcessingStatus.FAILED
    assert res_corrupt.errors[0].code == "corrupted_image"
    assert res_mismatch.status == ProcessingStatus.FAILED
    assert res_mismatch.errors[0].code == "mime_mismatch"


def test_oversized_image_fails_cleanly(tmp_path: Path):
    img = _write_image(tmp_path, "big.png", MINIMAL_PNG + (b"x" * 200))
    analyzer = RoadVisionAnalyzer(provider=FakeVisionProvider(), max_image_bytes=50)
    result = analyzer.analyze(ImageAnalysisRequest(report_id="rpt-106", image_path=str(img)))

    assert result.status == ProcessingStatus.FAILED
    assert result.errors[0].code == "image_too_large"


def test_provider_api_failure_is_handled_gracefully(tmp_path: Path):
    img = _write_image(tmp_path, "road.png", MINIMAL_PNG)
    provider = FakeVisionProvider(error=VisionProviderError("API timeout", code="api_network_error"))
    analyzer = RoadVisionAnalyzer(provider=provider)
    result = analyzer.analyze(ImageAnalysisRequest(report_id="rpt-107", image_path=str(img)))

    assert result.status == ProcessingStatus.FAILED
    assert result.model_name == "mock-vision-v1"
    assert result.errors[0].code == "api_network_error"
    assert result.uncertainty.level == UncertaintyLevel.HIGH


def test_low_confidence_output_is_marked_uncertain(tmp_path: Path):
    img = _write_image(tmp_path, "blurry.jpg", MINIMAL_JPEG)
    provider = FakeVisionProvider(
        response={
            "conditions": [
                {"label": "mud", "confidence": 0.38, "severity": "unknown", "notes": "Blurry photo."}
            ],
            "primary_condition": "mud",
            "overall_severity": "unknown",
            "confidence": 0.38,
            "explanation": "Photo is blurry; surface appears possibly muddy.",
            "is_road_image": True,
        }
    )
    analyzer = RoadVisionAnalyzer(provider=provider)
    result = analyzer.analyze(ImageAnalysisRequest(report_id="rpt-108", image_path=str(img)))

    assert result.status == ProcessingStatus.UNCERTAIN
    assert result.uncertainty.level == UncertaintyLevel.HIGH
    assert result.uncertainty.requires_human_review is True
    assert any("Low confidence" in w for w in result.warnings)


def test_non_road_image_is_marked_uncertain(tmp_path: Path):
    img = _write_image(tmp_path, "selfie.jpg", MINIMAL_JPEG)
    provider = FakeVisionProvider(
        response={
            "conditions": [{"label": "uncertain", "confidence": 0.2, "severity": "unknown"}],
            "primary_condition": "uncertain",
            "overall_severity": "unknown",
            "confidence": 0.2,
            "explanation": "Does not appear to be a road photograph.",
            "is_road_image": False,
        }
    )
    analyzer = RoadVisionAnalyzer(provider=provider)
    result = analyzer.analyze(ImageAnalysisRequest(report_id="rpt-109", image_path=str(img)))

    assert result.status == ProcessingStatus.UNCERTAIN
    assert result.primary_condition == RoadConditionLabel.UNCERTAIN
    assert any("may not show a road" in w for w in result.warnings)


def test_gemini_provider_requires_env_api_key(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    img = _write_image(tmp_path, "road.jpg", MINIMAL_JPEG)
    provider = GeminiVisionProvider()
    analyzer = RoadVisionAnalyzer(provider=provider)
    result = analyzer.analyze(ImageAnalysisRequest(report_id="rpt-110", image_path=str(img)))

    assert result.status == ProcessingStatus.FAILED
    assert result.errors[0].code == "missing_api_key"
