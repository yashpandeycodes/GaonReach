# Phase 7: Integration Guide for Member 2 (Backend) and Member 4 (GIS/Routing)

This guide documents the in-process Python interface exposed by Member 3 (`backend/app/intelligence/service.py`). No separate microservice is created, and no files owned by Members 1, 2, or 4 were modified.

---

## 1. Entry Point: `GaonReachIntelligenceService`

```python
from app.intelligence import GaonReachIntelligenceService

service = GaonReachIntelligenceService()
```

All dependencies (`vision`, `speech`, `extractor`, `passability`, `evidence`) can be injected for testing or custom configuration.

---

## 2. Independent Operations for Member 2 (FastAPI Backend)

| Operation | Method | Input Schema | Output Schema |
| --- | --- | --- | --- |
| **A. Road Image Analysis** | `service.analyze_image(req)` | `ImageAnalysisRequest` | `ImageAnalysisResult` |
| **B. Audio → Transcript → Report** | `service.transcribe_and_extract(req, location=None)` | `SpeechTranscriptionRequest` | `(SpeechTranscriptionResult, ReportExtractionResult)` |
| **Text-only Extraction** | `service.extract_text_report(req)` | `ReportExtractionRequest` | `ReportExtractionResult` |
| **C. Vehicle Passability** | `service.assess_vehicle_passability(req)` | `VehiclePassabilityRequest` | `VehiclePassabilityResult` |
| **D. Evidence Intelligence** | `service.assess_evidence(req)` | `EvidenceAssessmentRequest` | `EvidenceAssessmentResult` |
| **E. Combined Pipeline** | `service.process(report_id=..., ...)` | Any subset of image/speech/extraction/evidence requests + `vehicle_types` | `CombinedIntelligenceResult` |

### Fault-Isolation Behavior
- Failures inside one modality (e.g., speech API timeout) return structured `IntelligenceError` objects inside that sub-result and `errors`, with overall `status="partial"`—other modalities still succeed.
- Missing road attributes (e.g., width, depth, conditions) keep `passability="unknown"` rather than `"suitable"`.
- Member 2's report service should persist the citizen report even if AI enrichment returns `status="failed"` or `"uncertain"`.

---

## 3. Contract Alignment Notes with Member 2's Provisional `AI_CONTRACT.md`

During Phase 7 inspection, `origin/feature/backend` contained a provisional `contracts/integration/AI_CONTRACT.md`. Key alignments to ratify before merging branches:

| Concept | Member 3 (`app.intelligence`) | Member 2 provisional contract | Alignment Plan |
| --- | --- | --- | --- |
| Image input | `image_path` (validated local file) | `image_bytes` + `content_type` | Add a thin temp-file or bytes adapter in Member 2/3 integration PR. |
| Audio input | `audio_path` (validated local file) | `audio_bytes` + `content_type` | Same thin bytes adapter during integration. |
| Passability enum | `suitable / restricted / unsuitable / unknown` | `passable / caution / impassable / unknown` | `export_passability_for_routing()` already maps both fields (`passability` + `suitability`). |
| Source provenance | `community_reported`, `ai_inferred`, `admin_reviewed`, `field_verified`, `system_derived` | `provenance="ai_inferred"` etc. | Map `source_type` → `provenance`. |
| Confidence | `0.0..1.0` or `None` (never invented) | `0.0..1.0` or `None` | Already aligned. |
| Human review | `uncertainty.requires_human_review=True` | `requires_human_verification=True` | Direct field mapping. |

---

## 4. Output Format for Member 4 (GIS / Routing & Simulation)

Call:

```python
payload = service.export_passability_for_routing(
    passability_result,
    evidence_result=evidence_result,
)
```

Output dictionary:

```json
{
  "segment_id": "seg-20",
  "road_segment_id": "seg-20",
  "vehicle_type": "ambulance",
  "passability": "restricted",
  "suitability": "caution",
  "status": "success",
  "confidence": 0.82,
  "evidence_quality": "moderate",
  "freshness_status": "fresh",
  "has_conflict": false,
  "reasons": ["..."],
  "warnings": ["..."],
  "requires_human_review": true,
  "assessed_at": "2026-12-30T14:40:00+00:00"
}
```

Member 4 can consume `segment_id`, `vehicle_type`, `suitability`, `reasons`, `evidence_quality`, and `warnings` inside graph routing and monsoon simulation without any coupling to AI internals.

---

## 5. Error Codes

Common recoverable `IntelligenceError.code` values:
- Vision: `missing_image_input`, `image_not_found`, `unsupported_file_type`, `empty_image`, `image_too_large`, `corrupted_image`, `mime_mismatch`, `missing_api_key`, `api_http_error`, `api_network_error`, `malformed_response`
- Speech: `missing_audio_input`, `audio_not_found`, `unsupported_audio_format`, `empty_audio`, `audio_too_large`, `corrupted_audio`, `mime_mismatch`, `missing_api_key`, `api_http_error`, `api_network_error`, `malformed_response`
- Extraction: `empty_report_text`, `missing_transcript_for_extraction`, `extraction_service_error`
- Passability / Evidence: `missing_road_segment_id`, `missing_vehicle_profile`, `invalid_evidence_records`
- Pipeline: `no_inputs_provided`, `unexpected_module_error`

---

## 6. How to Run Tests

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests/intelligence -v
```
