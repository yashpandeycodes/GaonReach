"""Public interfaces (contracts) for GaonReach intelligence modules.

What is an interface?
An interface defines *what* a module must do (its method name, inputs, and
output type) without locking in *how* it does it. This lets Member 2's backend
and Member 4's routing engine rely on consistent calls while Member 3 swaps in
real models later.

No FastAPI app, database access, or AI model code lives here.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional

from .schemas import (
    CombinedIntelligenceResult,
    EvidenceAssessmentRequest,
    EvidenceAssessmentResult,
    ImageAnalysisRequest,
    ImageAnalysisResult,
    PassabilityStatus,
    ReportExtractionRequest,
    ReportExtractionResult,
    SpeechTranscriptionRequest,
    SpeechTranscriptionResult,
    VehiclePassabilityRequest,
    VehiclePassabilityResult,
    VehicleType,
)


class IntelligenceModuleError(Exception):
    """Base exception raised by GaonReach intelligence modules."""

    def __init__(self, message: str, *, module: str = "intelligence", code: str = "intelligence_error") -> None:
        super().__init__(message)
        self.message = message
        self.module = module
        self.code = code


class ModuleNotImplementedError(IntelligenceModuleError):
    """Raised when a placeholder module has not been implemented yet."""

    def __init__(self, module: str) -> None:
        super().__init__(
            f"Module '{module}' is not implemented yet (planned for a later phase).",
            module=module,
            code="not_implemented",
        )


class VisionAnalyzer(ABC):
    """Interface for analyzing uploaded road photographs."""

    @abstractmethod
    def analyze(self, request: ImageAnalysisRequest) -> ImageAnalysisResult:
        """Analyze a road image and return structured condition predictions."""


class SpeechTranscriber(ABC):
    """Interface for transcribing citizen Hindi/English voice reports."""

    @abstractmethod
    def transcribe(self, request: SpeechTranscriptionRequest) -> SpeechTranscriptionResult:
        """Convert spoken audio into text with language and confidence info."""


class ReportExtractor(ABC):
    """Interface for extracting structured road facts from text reports."""

    @abstractmethod
    def extract(self, request: ReportExtractionRequest) -> ReportExtractionResult:
        """Extract conditions, severity, landmarks, and time references."""


class PassabilityAssessor(ABC):
    """Interface for explainable vehicle-specific passability assessment."""

    @abstractmethod
    def assess(self, request: VehiclePassabilityRequest) -> VehiclePassabilityResult:
        """Evaluate passability for one vehicle type with explicit reasons."""


class EvidenceEvaluator(ABC):
    """Interface for assessing freshness, confidence, duplicates, and conflicts."""

    @abstractmethod
    def evaluate(self, request: EvidenceAssessmentRequest) -> EvidenceAssessmentResult:
        """Aggregate road evidence items while keeping source types distinct."""


class IntelligencePipeline(ABC):
    """Interface for orchestrating multiple intelligence modules together."""

    @abstractmethod
    def process(
        self,
        *,
        report_id: str,
        image_request: Optional[ImageAnalysisRequest] = None,
        speech_request: Optional[SpeechTranscriptionRequest] = None,
        extraction_request: Optional[ReportExtractionRequest] = None,
        evidence_request: Optional[EvidenceAssessmentRequest] = None,
        vehicle_types: Optional[list[VehicleType]] = None,
    ) -> CombinedIntelligenceResult:
        """Run available intelligence steps and return a combined result."""


__all__ = [
    "IntelligenceModuleError",
    "ModuleNotImplementedError",
    "VisionAnalyzer",
    "SpeechTranscriber",
    "ReportExtractor",
    "PassabilityAssessor",
    "EvidenceEvaluator",
    "IntelligencePipeline",
    "PassabilityStatus",
]
