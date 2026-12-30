# GaonReach — AI/ML Integration Contract (Member 3)

> **Contract Status:** **Provisional** — Member 3 has no visible remote branch (`origin/feature/intelligence` unavailable) and `backend/app/intelligence/` is currently empty. All Python signatures below are proposed for Member 3 review and ratification.

---

## 1. Architectural Boundary

- Member 3 exclusively owns `backend/app/intelligence/`, `backend/tests/intelligence/`, `datasets/ai/`, and `docs/intelligence/`.
- Member 2 owns all public `/api/v1/ai/*` endpoints and orchestrates calls into `app.intelligence` in-process (no separate AI microservice).
- Client-submitted AI results are **never** accepted as authoritative; only backend-invoked Member 3 outputs are persisted with `provenance="ai_inferred"`.

---

## 2. Provisional Python Interfaces (`app.intelligence`)

### 2.1 Road Image Analysis (`analyze_road_image`)
```python
def analyze_road_image(
    *,
    image_bytes: bytes,
    content_type: str,
    village_id: str,
    segment_id: str | None = None,
) -> VisionAnalysisPayload: ...
```
- **Outputs (mapped to `vision.schema.json`):** `detected_condition` (`RoadCondition`), `severity` (`SeverityLevel`), `description`, optional `confidence` (`0.0..1.0` or `None`—never invented), `provenance="ai_inferred"`, `verification_status="pending_review"|"unverified"`, `requires_human_verification=True`, `limitations: list[str]`, `analyzed_at` (UTC).

### 2.2 Voice Transcription & Extraction (`analyze_voice_report`)
```python
def analyze_voice_report(
    *,
    audio_bytes: bytes,
    content_type: str,
    village_id: str,
    landmark_catalog: Sequence[Mapping[str, Any]] = (),
    language_hint: str | None = None,
) -> VoiceAnalysisPayload: ...
```
- **Outputs (mapped to `voice.schema.json`):** `transcript`, `language`, `extracted_landmark`, `extracted_landmark_id` (optional `L-xxx`), `extracted_issue` (`RoadCondition`), `reported_vehicle_restriction` (optional `VehicleCategory`), `time_reference`, optional `confidence` (`0.0..1.0` or `None`), `provenance="ai_inferred"`, `requires_human_verification=True`, `extraction_limitations: list[str]`, `analyzed_at` (UTC).

### 2.3 Vehicle Passability Estimation (`estimate_vehicle_passability`)
```python
def estimate_vehicle_passability(
    *,
    segment: Mapping[str, Any],
    vehicle: str,
    observations: Sequence[Mapping[str, Any]] = (),
) -> VehicleSuitabilityPayload: ...
```
- **Outputs (mapped to `passability.schema.json` and Member 4's `VehicleSuitabilityAssessment`):** `segment_id`, `vehicle`, `suitability` (`passable|caution|impassable|unknown`), `condition`, `restriction_codes`, `supporting_reasons`, `evidence_references`, `provenance`, `verification_status`, `freshness_status`, `evidence_timestamp`, optional `confidence` (`None` if unavailable), `uncertainty_notes`, `disclaimer`.

### 2.4 Evidence Assessment (`assess_segment_evidence`)
```python
def assess_segment_evidence(
    *,
    segment_id: str,
    observations: Sequence[Mapping[str, Any]],
    reference_timestamp: datetime,
) -> EvidenceAssessmentPayload: ...
```
- **Covers (mapped to `evidence.schema.json`):** `has_conflicting_observations`, `conflicting_observation_ids`, `is_stale`, `report_count`, `missing_evidence`, `requires_human_verification`, `freshness_status`, `recommended_verification_status`, `notes`.

---

## 3. Provisional Exception & Unavailability Contract

Proposed base exception hierarchy in `app.intelligence.exceptions`:
- `IntelligenceError` (base)
- `UnsupportedIntelligenceInputError` -> HTTP `422`
- `IntelligenceModelUnavailableError` / `IntelligenceProviderTimeoutError` -> HTTP `503` (`AI_SERVICE_UNAVAILABLE`)

**Report Resilience Guarantee:** If `analyze_road_image` or `analyze_voice_report` raises `IntelligenceError` during citizen report enrichment, Member 2's report service MUST still persist the citizen report with `ai_analysis_status="failed"` or `"unavailable"`.

---

## 4. Safety, Integrity & Dependency Rules

1. Never invent model accuracy, training claims, or artificial `1.0` confidence scores.
2. Never treat AI inference as human verification or auto-set `is_closed_confirmed=true`.
3. Never guarantee real-world road safety or vehicle clearance.
4. Unknown evidence remains `suitability="unknown"` / `condition="unknown"`.
5. Coordinate runtime AI Python dependencies (e.g., Whisper/vision clients) with Member 2 before merging into `backend/requirements.txt`, and record any required env vars in `backend/.env.example`.
