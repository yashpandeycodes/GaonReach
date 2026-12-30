# Phase 3: Voice Intelligence (`speech/`)

## 1. Beginner Concepts

- **Speech Recognition:** Teaching/using a model to hear human speech in an audio clip and figure out the spoken words.
- **Transcription:** Turning that recognized speech into written text.
- **Language Detection:** Identifying which language is being spoken (`hi`, `en`, `hi_en`, etc.).
- **Confidence:** How sure the system is about the transcript. **Important:** Not every model returns a calibrated acoustic confidence score — when unavailable, GaonReach keeps `confidence: null` instead of guessing a fake number.

---

## 2. Selected Approach

**Google Gemini Multimodal Audio API (`gemini-2.5-flash`)** via Python's built-in `urllib.request`, wrapped behind a pluggable `SpeechProvider` interface.

### Why this approach was chosen
- Supports **Hindi (`hi`)**, **English (`en`)**, and **mixed Hindi-English (`hi_en`)** code-switching in one service.
- Reuses `GEMINI_API_KEY` from Phase 2 — no second paid service needed.
- Zero extra heavy Python packages (works smoothly on Python `3.15.3` without `torch`/`whisper`/`ffmpeg`).
- Easy to swap for an offline/local model (e.g., `faster-whisper`) later if privacy policy requires keeping audio on-device.

---

## 3. Supported Formats & Validation

- Allowed extensions: `.wav`, `.mp3`, `.m4a`, `.ogg`, `.flac`, `.webm`
- Maximum file size: `15 MB` (configurable)
- Validates file existence, non-empty size, extension, and **magic-byte headers** (blocks renamed or corrupted files).
- Remote `audio_url` fetching is not implemented yet and returns `NOT_IMPLEMENTED`.

---

## 4. Environment Variables

| Variable | Required | Default | Purpose |
| --- | --- | --- | --- |
| `GEMINI_API_KEY` | Yes (live calls only) | *(none)* | Shared Gemini API key. |
| `GAONREACH_SPEECH_MODEL` | No | `gemini-2.5-flash` | Gemini model ID for audio transcription. |
| `GAONREACH_SPEECH_TIMEOUT_SECONDS` | No | `45` | HTTP timeout in seconds. |

---

## 5. Privacy & Reliability

- No raw audio bytes or transcripts are logged by this module.
- Audio files are read into memory temporarily for the request and not stored permanently.
- API keys are read strictly from environment variables.
- Unclear or missing speech is marked `[unclear]` or `is_incomplete_or_unclear: true` — missing words are never fabricated.
- Sending sensitive citizen audio to an external cloud API requires explicit project consent/policy before production deployment.

---

## 6. Limitations

- Background traffic, wind, rain, and low-quality phone microphones reduce accuracy.
- Heavy regional dialects or Indian languages beyond Hindi/English are **not** tested or promised yet.
- Live transcription requires internet access and `GEMINI_API_KEY`.
- Gemini does not always expose a calibrated word-level confidence score; `confidence` remains `None` when unavailable.

---

## 7. How to Run Tests

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests/intelligence -v
```
