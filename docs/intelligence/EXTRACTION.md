# Phase 4: Road Report Information Extraction (`extraction/`)

## 1. Selected Approach

**Explainable Rule-Based Extraction** (`RuleBasedReportExtractor`) using pure Python dictionaries and regex patterns—zero API cost, instant offline execution, 100% deterministic, and no citizen text leaves the machine.

The extractor implements the `ReportExtractor` interface from Phase 1, so a future LLM-based extractor can be plugged in behind the same interface later if needed.

*(Why not jump straight to an LLM? An LLM adds API cost, internet latency, privacy considerations for citizen text, and risk of hallucinating details. Starting with explainable rules gives a reliable, auditable baseline.)*

---

## 2. Extracted Fields (`ReportExtractionResult`)

- `original_text` — Exact citizen text preserved unchanged.
- `condition_labels` — Standardized labels (`waterlogging`, `mud`, `pothole`, `damaged_surface`, `erosion`, `narrow_passage`, `obstruction`, `unpaved`, `normal`, or `uncertain`).
- `severity` & `severity_description` — Estimated only from explicit wording (otherwise `unknown`).
- `landmarks` — Common rural landmarks (`school`, `primary school`, `bridge`, `temple`, `hospital`, `bus stand`, `market`, etc.).
- `village_name` — Extracted only if explicitly stated (e.g., `"Rampur village"` or `"रामपुर गांव"`).
- `time_references` — Explicit phrases (`since morning`, `today`, `subah se`, `सुबह से`, etc.).
- `obstruction_details` & `waterlogging_or_mud_description`.
- `vehicle_restrictions` — Explicit vehicle impact mentions (e.g., `bike`, `ambulance`, `tractor`).
- `extracted_facts` vs `uncertain_interpretations` — Clearly separates stated facts from missing/unverified details.
- `location` — Passed through only if provided; **never invented**.
- `confidence` — Left `None` because rule matching does not produce a calibrated probability.

---

## 3. Supported Language Behaviour

- **English (`en`)**
- **Hindi in Devanagari (`hi`)**
- **Common Hinglish / Romanized Hindi (`hi_en`)**

---

## 4. End-to-End Flow: Audio → Transcription → Structured Report

```mermaid
flowchart LR
    A["Audio File (.wav/.mp3/...)"] --> S["RoadSpeechTranscriber (Phase 3)"]
    S --> T["SpeechTranscriptionResult"]
    T --> P["extract_from_transcription()"]
    P --> E["RuleBasedReportExtractor (Phase 4)"]
    E --> R["ReportExtractionResult"]
```

---

## 5. Uncertainty Handling

- Empty input returns `status="failed"` with error `empty_report_text`.
- Vague or unrecognized phrases return `condition_labels=["uncertain"]`, `status="uncertain"`, and `uncertainty.level="high"`.
- If the source speech transcript was flagged `is_incomplete_or_unclear=True`, extraction keeps high uncertainty and appends a warning.

---

## 6. How to Run Tests

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests/intelligence -v
```
