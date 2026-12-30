# GaonReach Intelligence Documentation (Member 3)

This folder documents the design, contracts, evaluation results, and limitations of GaonReach's AI/ML and intelligence layer (`backend/app/intelligence/`).

---

## 1. Module Architecture

| Module | Path | Responsibility | Interface |
| --- | --- | --- | --- |
| **Schemas** | `backend/app/intelligence/schemas.py` | Shared Pydantic v2 data contracts, enums, bounds validation, and uncertainty metadata. | — |
| **Interfaces** | `backend/app/intelligence/interfaces.py` | Abstract base classes defining how each module is called, plus shared exceptions. | All ABCs |
| **Vision** | `backend/app/intelligence/vision/` | Analyse citizen road photographs for visible conditions (potholes, waterlogging, mud, obstructions, etc.). | `VisionAnalyzer` |
| **Speech** | `backend/app/intelligence/speech/` | Convert Hindi and English voice reports into text while flagging unclear/incomplete audio. | `SpeechTranscriber` |
| **Extraction** | `backend/app/intelligence/extraction/` | Extract road conditions, severity, landmarks, and time references from text/transcripts without inventing coordinates. | `ReportExtractor` |
| **Passability** | `backend/app/intelligence/passability/` | Explainable rule-based assessment per vehicle type (`suitable`, `restricted`, `unsuitable`, `unknown`) with reasons and warnings. | `PassabilityAssessor` |
| **Evidence** | `backend/app/intelligence/evidence/` | Assess freshness, confidence, duplicates, and conflicts while separating community-reported, AI-inferred, and field-verified evidence. | `EvidenceEvaluator` |
| **Evaluation** | `backend/app/intelligence/evaluation/` | Benchmarking and accuracy/uncertainty evaluation utilities using curated assets in `datasets/ai/`. | — |
| **Prompts** | `backend/app/intelligence/prompts/` | Versioned prompt templates for future multimodal or text-extraction API calls. | — |

---

## 2. Data Flow

```mermaid
flowchart LR
    Img["Citizen Road Photo"] --> V["vision (VisionAnalyzer)"]
    Aud["Voice Report (Hindi/English)"] --> S["speech (SpeechTranscriber)"]
    S --> E["extraction (ReportExtractor)"]
    V --> Ev["evidence (EvidenceEvaluator)"]
    E --> Ev
    Field["Field Verification (optional)"] --> Ev
    Ev --> P["passability (PassabilityAssessor)"]
    Ev --> Out["CombinedIntelligenceResult"]
    P --> Out
    Out --> M2["Member 2: Backend / DB"]
    Out --> M4["Member 4: GIS / Routing"]
```

**Core design rules:**
- Raw citizen reports (`community_reported`), model guesses (`ai_inferred`), and verified inspections (`field_verified`) are always tagged separately.
- Missing GPS coordinates stay `None` — they are never guessed or invented.
- Every AI/derived output carries `UncertaintyInfo` (`requires_human_review=True` by default) and never guarantees that a road is safe.

---

## 3. Schema Responsibilities (`schemas.py`)

| Contract | Request Schema | Result Schema |
| --- | --- | --- |
| Image analysis | `ImageAnalysisRequest` | `ImageAnalysisResult` (uses `DetectedCondition`) |
| Speech transcription | `SpeechTranscriptionRequest` | `SpeechTranscriptionResult` |
| Report extraction | `ReportExtractionRequest` | `ReportExtractionResult` (`extracted_facts` vs `uncertain_interpretations`) |
| Vehicle passability | `VehiclePassabilityRequest` | `VehiclePassabilityResult` (default `unknown` + safety disclaimer warning) |
| Evidence intelligence | `EvidenceAssessmentRequest` (uses `EvidenceItem`) | `EvidenceAssessmentResult` (separate counts by `SourceType`) |
| Combined output | — | `CombinedIntelligenceResult` |

Shared helper types: `GeoLocation`, `UncertaintyInfo`, `IntelligenceError`, and enums (`ProcessingStatus`, `RoadConditionLabel`, `SeverityLevel`, `SourceType`, `EvidenceFreshness`, `PassabilityStatus`, `VehicleType`, `LanguageCode`, `UncertaintyLevel`).

---

## 4. How to Run Tests

From the repository root:

```powershell
python -m pytest backend/tests/intelligence -v
```

> **Note:** As of Phase 1 inspection, `pydantic` (`2.14.4`) is installed, while `pytest` is **not** yet installed in the active Python environment (`Python 3.15.3`). Install `pytest` inside your agreed virtual environment (or coordinate with Member 2 before updating any shared requirements file):
> ```powershell
> python -m pip install pytest
> ```

---

## 5. Phase Documentation

- [VISION.md](./VISION.md) — Phase 2 computer vision approach, environment variables, validation rules, supported categories, and limitations.
- [SPEECH.md](./SPEECH.md) — Phase 3 voice intelligence (speech-to-text) approach, privacy rules, supported audio formats, language support, and limitations.
- [EXTRACTION.md](./EXTRACTION.md) — Phase 4 explainable rule-based information extraction and Speech → Extraction pipeline.
- [PASSABILITY.md](./PASSABILITY.md) — Phase 5 explainable vehicle-specific passability rules, configurable profiles, and Member 4 export format.
- [EVIDENCE.md](./EVIDENCE.md) — Phase 6 evidence freshness, quality, duplicate flagging, conflict handling, and verification separation.

---

## 6. Planned AI Components (Future Phases)

- **Vision (Phase 2 implemented):** Pluggable multimodal image understanding (`GeminiVisionProvider`) with strict image validation and offline-mocked tests.
- **Speech (Phase 3 implemented):** Pluggable Hindi/English/Hinglish speech-to-text (`GeminiSpeechProvider`) with audio header validation, privacy safeguards, and offline-mocked tests.
- **Extraction (Phase 4 implemented):** Explainable offline rule-based extractor (`RuleBasedReportExtractor`) for Hindi, English, and Hinglish plus `extract_from_transcription()` pipeline helper.
- **Passability (Phase 5 implemented):** Pure Python explainable rules (`RuleBasedPassabilityAssessor`) with configurable `VehicleProfile` defaults and Member 4 export helper.
- **Evidence (Phase 6 implemented):** Non-destructive freshness, quality, conflict, and duplicate evaluator (`RuleBasedEvidenceEvaluator`) with strict source separation.

---

## 7. Known Limitations

- Phase 6 implements vision, speech, extraction, passability, and evidence modules. Evaluation benchmarks (`evaluation/`) are planned for the next phase.
- Model predictions cannot guarantee physical road safety and must be paired with human review (e.g., Panchayat verification) before critical emergency decisions.
- Exact integration with Member 2's backend schemas/API and Member 4's road-segment IDs will be finalized when those branches are integrated.
