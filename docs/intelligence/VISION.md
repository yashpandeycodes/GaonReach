# Phase 2: Computer Vision Module (`vision/`)

## 1. Beginner Guide: Classification vs Detection vs Image Understanding

| Approach | Simple Explanation | Example Output | Best For |
| --- | --- | --- | --- |
| **Image Classification** | Gives the whole photo one label. | `"waterlogging"` | Simple yes/no or single-condition sorting. |
| **Object Detection** | Finds *where* objects are and draws boxes around them. | `pothole at [x1, y1, x2, y2]` | Counting/localizing specific objects after training on labeled boxes. |
| **Image Understanding (Multimodal LLM)** | Looks at the photo and explains what is visible in structured JSON. | `{conditions: [waterlogging, mud], explanation: "...", warnings: [...]}` | Mixed rural scenes, fast hackathon prototyping, handling blurry/non-road images honestly. |

**Selected approach:** **Image Understanding** using **Google Gemini Multimodal API** (`gemini-2.5-flash`) through Python's standard library (`urllib.request`), behind a pluggable `VisionProvider` interface.

### Why this approach was chosen
- Works immediately on Python `3.15.3` with **zero extra heavy dependencies** (no PyTorch/CUDA/OpenCV install).
- Handles multiple mixed rural conditions (e.g., mud + waterlogging together) without training a large model from scratch.
- Returns structured JSON matching `ImageAnalysisResult` in `schemas.py`, including explanations and uncertainty warnings.
- Free developer tier available via Google AI Studio; fast inference for a hackathon demo.
- Clean `VisionProvider` abstraction lets tests run offline with mock providers and lets us swap in a local CV model later without changing the caller interface.

---

## 2. Supported Categories

- `pothole`
- `waterlogging`
- `mud` (muddy road)
- `damaged_surface`
- `erosion`
- `narrow_passage`
- `obstruction` (visible obstruction)
- `unpaved`
- `normal` (apparently normal road)
- `uncertain` (blurry, dark, ambiguous, or non-road image)

---

## 3. Environment Variables

Never hardcode secrets. Set these in your shell before running live inference:

| Variable | Required | Default | Purpose |
| --- | --- | --- | --- |
| `GEMINI_API_KEY` | Yes (live calls only) | *(none)* | Google Gemini API key from Google AI Studio. |
| `GAONREACH_VISION_MODEL` | No | `gemini-2.5-flash` | Gemini multimodal model ID. |
| `GAONREACH_VISION_TIMEOUT_SECONDS` | No | `30` | HTTP request timeout in seconds. |

PowerShell example:

```powershell
$env:GEMINI_API_KEY = "your-api-key-here"
```

---

## 4. What the Module Validates

1. File exists and is readable.
2. Extension is supported (`.jpg`, `.jpeg`, `.png`, `.webp`).
3. File is non-empty and within size limit (default `10 MB`).
4. Magic bytes (actual file header) match a real image and match the file extension.
5. `image_url`-only inputs return `NOT_IMPLEMENTED` honestly (remote fetching is not implemented yet).

---

## 5. Limitations (What the Model Cannot Reliably Determine)

- **Exact physical measurements:** Cannot measure pothole depth, water depth, or exact road width from a single ordinary photograph.
- **Hidden hazards:** Cannot see submerged potholes, soft/collapsing soil beneath standing water, or hazards outside the camera frame.
- **Safety guarantee:** An `"apparently normal"` prediction never proves a road is safe for an ambulance or any other vehicle.
- **Lighting & blur:** Nighttime, heavy rain glare, dust, or blurry photos produce unreliable results and should be flagged as `uncertain`.
- **Single-frame bias:** A photo only shows one moment and one spot along a road segment.
- **Internet & key required for live mode:** Live `GeminiVisionProvider` needs internet access and `GEMINI_API_KEY`; unit tests run offline via mocks.

---

## 6. How to Run Tests

From the repository root:

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests/intelligence -v
```
