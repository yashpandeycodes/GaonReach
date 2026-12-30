# GaonReach — Member 3 Evaluation & Reliability Report (Phase 8)

> **Important honesty notice:** Automated tests and synthetic fixtures verify code correctness and safety invariants. They do **not** prove real-world field accuracy on unseen rural Indian road photographs, noisy citizen voice recordings, or regional dialects.

---

## 1. Test Environment

- **Branch:** `yash`
- **OS:** Windows (PowerShell)
- **Python:** `3.15.3` (`.venv\Scripts\python.exe`)
- **Installed packages:** `pydantic 2.14.4`, `pytest 9.2.0`
- **External API keys set:** None (`GEMINI_API_KEY` not configured during this run)

---

## 2. Full Pytest Suite Results (Measured)

Command run:

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests/intelligence -v
```

| Metric | Result |
| --- | --- |
| **Passed** | **73** |
| **Failed** | **0** |
| **Skipped** | **0** |
| **Dependency errors** | **0** |
| **External service failures** | None (external APIs mocked offline) |
| **Runtime** | `0.40s` |

Breakdown by test file:
- `test_imports.py` — 2 passed
- `test_schemas.py` — 10 passed
- `test_vision.py` — 11 passed (offline mocked)
- `test_speech.py` — 8 passed (offline mocked)
- `test_extraction.py` — 11 passed
- `test_passability.py` — 11 passed
- `test_evidence.py` — 9 passed
- `test_pipeline.py` — 7 passed
- `test_evaluation.py` — 4 passed

---

## 3. Module-by-Module Evaluation

### A. Computer Vision (`vision/`)
- **Tested (offline mocked):** File validation (missing, empty, unsupported extension, corrupted header, MIME mismatch, oversized), `image_url`-only handling, API timeout/network failure, low-confidence → `uncertain`, non-road image → `uncertain`, missing `GEMINI_API_KEY`.
- **Not yet validated:** Live `GeminiVisionProvider` calls on real labelled rural road photographs (`datasets/ai/images/` currently has no real photos, and no `GEMINI_API_KEY` is set). **No accuracy/F1 numbers are reported for vision.**

### B. Voice Intelligence (`speech/`)
- **Tested (offline mocked):** Hindi, English, Hinglish responses, invalid format, empty/corrupted/mismatched headers, service unavailable, empty/unclear transcripts (marked `[unclear]` / `is_incomplete_or_unclear=True`, never fabricated), missing `GEMINI_API_KEY`.
- **Not yet validated:** Live `GeminiSpeechProvider` calls on real noisy rural Hindi/English/Hinglish recordings (`datasets/ai/audio/` currently has no audio files). **No WER/accuracy numbers are reported for speech.**

### C. Information Extraction (`extraction/`) — Measured on Synthetic Fixtures
Evaluated on **10 clearly labelled synthetic Hindi/English/Hinglish fixtures** (`datasets/ai/samples/extraction_eval.json`).

| Metric | Before Phase 8 Fixes | After Phase 8 Fixes |
| --- | --- | --- |
| Conditions — Precision | `1.000` (TP=11, FP=0) | `1.000` (TP=13, FP=0) |
| Conditions — Recall | `0.846` (FN=2) | `1.000` (FN=0) |
| Conditions — F1 | `0.917` | `1.000` |
| Landmarks — Precision | `0.889` (TP=8, FP=1) | `1.000` (TP=8, FP=0) |
| Landmarks — Recall | `1.000` (FN=0) | `1.000` (FN=0) |
| Landmarks — F1 | `0.941` | `1.000` |
| Severity exact matches | `10 / 10` | `10 / 10` |

*Caveat:* `1.000` on 10 small synthetic cases means those specific rules pass—it is **not** a generalization score for arbitrary citizen text.

### D. Vehicle Passability (`passability/`) — Hypothetical Scenarios
Evaluated on **8 clearly labelled hypothetical cases** (`datasets/ai/samples/passability_eval.json`):
- **Passed:** `8 / 8`
- Verified invariants: waterlogging affects assessment, obstructions trigger `unsuitable`, missing width prevents `suitable` for ambulance, stale/conflicting evidence prevents `suitable`, tractor vs motorcycle respond differently to mud.

### E. Evidence Intelligence (`evidence/`)
- Unit-tested (`9 / 9` passed): fresh field-verified, stale, monsoon-mode tightened thresholds (`2h`/`6h`), missing timestamp stays `unknown`, conflicts preserved and flagged, duplicates excluded from `independent_source_count`, AI predictions never count as field verification, `admin_reviewed` separated from `field_verified`, incomplete/invalid records handled cleanly.

---

## 4. Bugs Found & Improvements Made in Phase 8

Running the new `evaluation/` harness caught **3 real extraction bugs**, all fixed immediately:

1. **False positive landmark (`ext-05`):** `"mandi"` matched as a substring inside `"Mandir"`, causing `"temple"` reports to also tag `"market"`.
   - **Fix:** Updated `_phrase_matches()` in `extraction/extractor.py` to match ASCII phrases on regex word boundaries (`\b...\b`).
2. **Missed Hindi damaged surface (`ext-06`):** `"अस्पताल वाली कच्ची सड़क बहुत खराब और टूटी है।"` missed `damaged_surface` because only adjacent `"टूटी सड़क"` / `"सड़क टूटी"` were listed.
   - **Fix:** Added `"टूटी है"` to `DAMAGED_SURFACE` rules in `extraction/rules.py`.
3. **Missed Hindi masculine inflection (`ext-10`):** `"रास्ता संकरा है"` missed `narrow_passage` because only feminine `"संकरी"` was listed.
   - **Fix:** Added `"संकरा"` and `"sankra"` to `NARROW_PASSAGE` rules in `extraction/rules.py`.

---

## 5. Known Limitations & Features Not Yet Validated

- Live Gemini API vision and speech calls have not been tested against real rural road photos or voice clips.
- Non-Hindi/non-English regional Indian languages are not supported or tested.
- Rule-based extraction can still miss phrasing variations, spelling typos, or sarcasm/negations (e.g., `"no waterlogging"` is not yet negated).
- Passability thresholds are configurable illustrative defaults, not field-calibrated engineering limits.
- Integration contract alignment (`image_bytes`/`audio_bytes` adapters and enum ratification) with Member 2 and Member 4 is documented in [INTEGRATION.md](./INTEGRATION.md) and awaits branch merge coordination.

---

## 6. How to Re-Run Evaluation & Tests

```powershell
# Run full pytest suite
.\.venv\Scripts\python.exe -m pytest backend/tests/intelligence -v

# Run synthetic extraction & passability evaluation runners
.\.venv\Scripts\python.exe -c "import sys, json; sys.path.insert(0, 'backend'); from app.intelligence.evaluation import evaluate_extraction_fixtures, evaluate_passability_fixtures; print(json.dumps({'extraction': evaluate_extraction_fixtures(), 'passability': evaluate_passability_fixtures()}, indent=2))"
```
