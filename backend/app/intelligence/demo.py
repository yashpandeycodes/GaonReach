"""Local end-to-end demonstration runner for GaonReach Member 3 (AI/ML).

Runs completely offline using clearly labelled SYNTHETIC / MOCK data so teammates
and judges can see the full intelligence workflow without the frontend or live
API credentials.

Run from the repository root:
    .\\.venv\\Scripts\\python.exe -m backend.app.intelligence.demo
or:
    python -c "import sys; sys.path.insert(0, 'backend'); from app.intelligence.demo import main; main()"
"""

from __future__ import annotations

import json
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from .schemas import (
    EvidenceAssessmentRequest,
    EvidenceItem,
    ImageAnalysisRequest,
    LanguageCode,
    RoadConditionLabel,
    SeverityLevel,
    SourceType,
    SpeechTranscriptionRequest,
    VehicleType,
)
from .service import GaonReachIntelligenceService
from .speech import RoadSpeechTranscriber, SpeechProvider, ValidatedAudio
from .vision import RoadVisionAnalyzer, ValidatedImage, VisionProvider

# Minimal valid file headers strictly for offline demonstration.
_DEMO_JPEG = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x01\x00H\x00H\x00\x00\xff\xd9"
_DEMO_WAV = b"RIFF$\x00\x00\x00WAVEfmt \x10\x00\x00\x00"


class _MockDemoVisionProvider(VisionProvider):
    @property
    def model_name(self) -> str:
        return "mock-demo-vision (offline)"

    def analyze_image(self, image: ValidatedImage, prompt: str) -> dict[str, Any]:
        return {
            "conditions": [
                {
                    "label": "waterlogging",
                    "confidence": 0.84,
                    "severity": "moderate",
                    "notes": "Standing water visible across the road lane (synthetic demo output).",
                }
            ],
            "primary_condition": "waterlogging",
            "overall_severity": "moderate",
            "confidence": 0.84,
            "explanation": "Standing water covers part of the visible road surface.",
            "warnings": ["Water depth cannot be measured from a single photograph."],
            "is_road_image": True,
        }


class _MockDemoSpeechProvider(SpeechProvider):
    @property
    def model_name(self) -> str:
        return "mock-demo-speech (offline)"

    def transcribe_audio(
        self,
        audio: ValidatedAudio,
        prompt: str,
        *,
        language_hint: LanguageCode = LanguageCode.UNKNOWN,
    ) -> dict[str, Any]:
        return {
            "transcript": "स्कूल के पास पानी भरा है और बाइक निकलने में दिक्कत हो रही है।",
            "detected_language": "hi",
            "confidence": None,
            "is_incomplete_or_unclear": False,
            "warnings": ["Synthetic mock transcript for demonstration only."],
        }


def run_demo() -> dict[str, Any]:
    """Execute the 9-step Member 3 demonstration scenario offline."""
    now = datetime.now(timezone.utc)
    service = GaonReachIntelligenceService(
        vision=RoadVisionAnalyzer(provider=_MockDemoVisionProvider()),
        speech=RoadSpeechTranscriber(provider=_MockDemoSpeechProvider()),
    )

    with tempfile.TemporaryDirectory() as tmp:
        img_path = Path(tmp) / "demo_waterlogged_road.jpg"
        audio_path = Path(tmp) / "demo_citizen_report_hi.wav"
        img_path.write_bytes(_DEMO_JPEG)
        audio_path.write_bytes(_DEMO_WAV)

        image_request = ImageAnalysisRequest(
            report_id="demo-rpt-001",
            image_path=str(img_path),
            captured_at=now - timedelta(minutes=30),
        )
        speech_request = SpeechTranscriptionRequest(
            report_id="demo-rpt-001",
            audio_path=str(audio_path),
            language_hint=LanguageCode.HI,
            recorded_at=now - timedelta(minutes=28),
        )
        evidence_request = EvidenceAssessmentRequest(
            road_segment_id="hyp-seg-school-01",
            reference_time=now,
            items=[
                EvidenceItem(
                    evidence_id="demo-ev-citizen",
                    report_id="demo-rpt-001",
                    source_type=SourceType.COMMUNITY_REPORTED,
                    observed_at=now - timedelta(minutes=30),
                    condition_labels=[RoadConditionLabel.WATERLOGGING],
                    severity=SeverityLevel.MODERATE,
                ),
                EvidenceItem(
                    evidence_id="demo-ev-ai-vision",
                    report_id="demo-rpt-001",
                    source_type=SourceType.AI_INFERRED,
                    observed_at=now - timedelta(minutes=25),
                    condition_labels=[RoadConditionLabel.WATERLOGGING],
                    severity=SeverityLevel.MODERATE,
                    confidence=0.84,
                ),
            ],
        )

        combined = service.process(
            report_id="demo-rpt-001",
            road_segment_id="hyp-seg-school-01",
            image_request=image_request,
            speech_request=speech_request,
            evidence_request=evidence_request,
            vehicle_types=[
                VehicleType.TWO_WHEELER,
                VehicleType.AMBULANCE,
                VehicleType.TRACTOR,
            ],
            road_width_meters=3.4,
            road_surface="paved",
        )

        routing_exports = [
            service.export_passability_for_routing(
                pa,
                evidence_result=combined.evidence_assessment,
            )
            for pa in combined.passability_assessments
        ]

    return {
        "notice": "SYNTHETIC / MOCK DEMONSTRATION DATA — NOT REAL FIELD DATA",
        "scenario": (
            "Citizen submits a road photo and a Hindi voice report describing "
            "waterlogging near a school; Member 3 analyzes both, evaluates evidence "
            "freshness/quality, assesses vehicle passability, and exports routing-ready output."
        ),
        "combined_intelligence_result": combined.model_dump(mode="json"),
        "member_4_routing_exports": routing_exports,
    }


def main() -> None:
    output = run_demo()
    print(json.dumps(output, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
