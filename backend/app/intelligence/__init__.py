"""GaonReach Member 3 AI/ML and intelligence package.

Exports the shared Pydantic schemas, enums, and abstract module interfaces
used across vision, speech, extraction, passability, evidence, and evaluation.
"""

from .interfaces import (
    EvidenceEvaluator,
    IntelligenceModuleError,
    IntelligencePipeline,
    ModuleNotImplementedError,
    PassabilityAssessor,
    ReportExtractor,
    SpeechTranscriber,
    VisionAnalyzer,
)
from .schemas import (
    CombinedIntelligenceResult,
    DetectedCondition,
    EvidenceAssessmentRequest,
    EvidenceAssessmentResult,
    EvidenceFreshness,
    EvidenceItem,
    GeoLocation,
    ImageAnalysisRequest,
    ImageAnalysisResult,
    IntelligenceError,
    LanguageCode,
    PassabilityStatus,
    ProcessingStatus,
    ReportExtractionRequest,
    ReportExtractionResult,
    RoadConditionLabel,
    SeverityLevel,
    SourceType,
    SpeechTranscriptionRequest,
    SpeechTranscriptionResult,
    UncertaintyInfo,
    UncertaintyLevel,
    VehiclePassabilityRequest,
    VehiclePassabilityResult,
    VehicleType,
)
from .service import GaonReachIntelligenceService

__all__ = [
    # Orchestration service
    "GaonReachIntelligenceService",
    # Interfaces & exceptions
    "IntelligenceModuleError",
    "ModuleNotImplementedError",
    "VisionAnalyzer",
    "SpeechTranscriber",
    "ReportExtractor",
    "PassabilityAssessor",
    "EvidenceEvaluator",
    "IntelligencePipeline",
    # Enums
    "ProcessingStatus",
    "RoadConditionLabel",
    "SeverityLevel",
    "SourceType",
    "EvidenceFreshness",
    "PassabilityStatus",
    "VehicleType",
    "LanguageCode",
    "UncertaintyLevel",
    # Shared helper schemas
    "GeoLocation",
    "UncertaintyInfo",
    "IntelligenceError",
    # Requests & Results
    "DetectedCondition",
    "ImageAnalysisRequest",
    "ImageAnalysisResult",
    "SpeechTranscriptionRequest",
    "SpeechTranscriptionResult",
    "ReportExtractionRequest",
    "ReportExtractionResult",
    "VehiclePassabilityRequest",
    "VehiclePassabilityResult",
    "EvidenceItem",
    "EvidenceAssessmentRequest",
    "EvidenceAssessmentResult",
    "CombinedIntelligenceResult",
]
