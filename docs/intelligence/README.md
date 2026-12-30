# GaonReach Intelligence Documentation (Member 3 — Final)

Complete documentation for Member 3's AI/ML and intelligence layer (`backend/app/intelligence/`).

---

## 1. Complete Architecture

```mermaid
flowchart LR
    Img["Citizen Road Photo"] --> V["vision (RoadVisionAnalyzer)"]
    Aud["Voice Report (Hindi/English)"] --> S["speech (RoadSpeechTranscriber)"]
    S --> E["extraction (RuleBasedReportExtractor)"]
    V --> Ev["evidence (RuleBasedEvidenceEvaluator)"]
    E --> Ev
    Field["Field Verification (optional)"] --> Ev
    Ev --> P["passability (RuleBasedPassabilityAssessor)"]
    Ev --> Svc["GaonReachIntelligenceService"]
    P --> Svc
    Svc --> M2["Member 2: FastAPI Backend"]
    Svc --> M4["Member 4: GIS / Routing & Simulation"]
```

---

## 2. Module Responsibilities

| Module | Path | Responsibility |
| --- | --- | --- |
| **Schemas** | `backend/app/intelligence/schemas.py` | Shared Pydantic v2 data contracts, enums, validation, and uncertainty metadata. |
| **Interfaces** | `backend/app/intelligence/interfaces.py` | Abstract base classes and shared exceptions (`IntelligenceModuleError`, `ModuleNotImplementedError`). |
| **Vision** | `backend/app/intelligence/vision/` | Image magic-byte/size validation + pluggable multimodal analysis (`GeminiVisionProvider`). |
| **Speech** | `backend/app/intelligence/speech/` | Audio magic-byte/size validation + pluggable Hindi/English/Hinglish STT (`GeminiSpeechProvider`). |
| **Extraction** | `backend/app/intelligence/extraction/` | Offline explainable rule-based extraction + `extract_from_transcription()` pipeline helper. |
| **Passability** | `backend/app/intelligence/passability/` | Configurable `VehicleProfile` rules + `RuleBasedPassabilityAssessor` + `export_segment_suitability()`. |
| **Evidence** | `backend/app/intelligence/evidence/` | Non-destructive freshness, qualitative quality, duplicate flagging, conflict preservation, and source separation. |
| **Service** | `backend/app/intelligence/service.py` | Fault-isolated `GaonReachIntelligenceService` exposing operations A–E and Member 4 routing export. |
| **Evaluation** | `backend/app/intelligence/evaluation/` | Pure-Python precision/recall/F1 helpers and repeatable synthetic fixture runners. |
| **Demo** | `backend/app/intelligence/demo.py` | Offline 9-step demonstration runner using clearly labelled synthetic/mock data. |
| **Prompts** | `backend/app/intelligence/prompts/` | Versioned prompt templates for Gemini vision and speech API calls. |

---

## 3. Setup Instructions

```powershell
# Activate existing virtual environment
.\.venv\Scripts\Activate.ps1

# Install required packages (only Pydantic and Pytest are needed)
.\.venv\Scripts\python.exe -m pip install pydantic pytest
```

---

## 4. Dependency Requirements

- **Python:** Tested on `Python 3.15.3` (Windows)
- **Runtime:** `pydantic` (`2.14.4`) — all HTTP calls, validation, extraction, passability, evidence, and evaluation use Python standard library only.
- **Testing:** `pytest` (`9.2.0`)

*(Coordinate with Member 2 before editing any shared root `requirements.txt`.)*

---

## 5. Environment Variables

See [`backend/app/intelligence/.env.example`](../../backend/app/intelligence/.env.example).

| Variable | Required | Default | Purpose |
| --- | --- | --- | --- |
| `GEMINI_API_KEY` | Live Vision/Speech only | *(none)* | Google Gemini API key (never hardcoded or committed). |
| `GAONREACH_VISION_MODEL` | No | `gemini-2.5-flash` | Vision model ID. |
| `GAONREACH_VISION_TIMEOUT_SECONDS` | No | `30` | Vision HTTP timeout (seconds). |
| `GAONREACH_SPEECH_MODEL` | No | `gemini-2.5-flash` | Speech model ID. |
| `GAONREACH_SPEECH_TIMEOUT_SECONDS` | No | `45` | Speech HTTP timeout (seconds). |

---

## 6. Running the Tests

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests/intelligence -v
```

---

## 7. Running the Offline Demonstration

```powershell
.\.venv\Scripts\python.exe -c "import sys; sys.path.insert(0, 'backend'); from app.intelligence.demo import main; main()"
```

No frontend, internet access, or API key is required for the mock demo.

---

## 8. API and Service Interfaces

Import from `app.intelligence`:

- `service = GaonReachIntelligenceService()`
- `service.analyze_image(ImageAnalysisRequest) -> ImageAnalysisResult`
- `service.transcribe_and_extract(SpeechTranscriptionRequest) -> (SpeechTranscriptionResult, ReportExtractionResult)`
- `service.extract_text_report(ReportExtractionRequest) -> ReportExtractionResult`
- `service.assess_vehicle_passability(VehiclePassabilityRequest) -> VehiclePassabilityResult`
- `service.assess_evidence(EvidenceAssessmentRequest) -> EvidenceAssessmentResult`
- `service.process(...) -> CombinedIntelligenceResult`
- `service.export_passability_for_routing(passability_result, evidence_result=...) -> dict`

---

## 9. Phase & Reference Documents

- [VISION.md](./VISION.md) — Phase 2 Computer Vision
- [SPEECH.md](./SPEECH.md) — Phase 3 Voice Intelligence
- [EXTRACTION.md](./EXTRACTION.md) — Phase 4 Information Extraction
- [PASSABILITY.md](./PASSABILITY.md) — Phase 5 Vehicle Passability
- [EVIDENCE.md](./EVIDENCE.md) — Phase 6 Evidence Intelligence
- [INTEGRATION.md](./INTEGRATION.md) — Phase 7 Integration Guide (Members 2 & 4)
- [evaluation_report.md](./evaluation_report.md) — Phase 8 Evaluation & Reliability Report
- [HANDOVER.md](./HANDOVER.md) — Phase 9 Member 3 Handover Summary

---

## 10. Limitations & Troubleshooting

- **Live API key missing:** Returns `status="failed"` with `code="missing_api_key"`. Set `GEMINI_API_KEY` for live vision/speech calls, or run offline tests/demo.
- **No red squiggles fix:** In VS Code / IDE, select `.venv\Scripts\python.exe` as the Python interpreter.
- **Safety:** AI outputs are informational only, always carry `requires_human_review=True`, never invent GPS coordinates, and never guarantee safe passage.
- **Not yet validated live:** Real rural road images and real noisy Hindi/English voice clips still need live evaluation once collected with permission.

---

## 11. Integration Notes for Members 2 & 4

- **Member 2 (Backend):** Call `GaonReachIntelligenceService` in-process from FastAPI endpoints. Persist citizen reports even when AI returns `"failed"` or `"uncertain"`. Align `image_bytes`/`audio_bytes` adapters during merge (see [INTEGRATION.md](./INTEGRATION.md)).
- **Member 4 (GIS/Routing):** Consume `service.export_passability_for_routing(...)` for `segment_id`, `vehicle_type`, `suitability` (`passable | caution | impassable | unknown`), `reasons`, `evidence_quality`, `freshness_status`, `has_conflict`, and `warnings`.
