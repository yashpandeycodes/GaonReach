"""Vision model provider abstraction and Gemini multimodal REST adapter.

No API keys are ever hardcoded. Set GEMINI_API_KEY in your environment to use
live multimodal image understanding.
"""

from __future__ import annotations

import base64
import json
import os
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any
from urllib import error as urllib_error
from urllib import request as urllib_request

from ..interfaces import IntelligenceModuleError
from .validation import ValidatedImage

DEFAULT_GEMINI_MODEL = "gemini-3-flash-preview"
DEFAULT_TIMEOUT_SECONDS = 30.0
DEFAULT_PROMPT_PATH = (
    Path(__file__).resolve().parents[1] / "prompts" / "road_condition_vision.txt"
)


class VisionProviderError(IntelligenceModuleError):
    """Raised when the vision model/API call fails or returns invalid data."""

    def __init__(self, message: str, *, code: str = "provider_error") -> None:
        super().__init__(message, module="vision", code=code)


def load_vision_prompt(prompt_path: Path | None = None) -> str:
    """Load the road-condition analysis prompt template from disk."""
    path = prompt_path or DEFAULT_PROMPT_PATH
    try:
        return path.read_text(encoding="utf-8").strip()
    except OSError as exc:
        raise VisionProviderError(
            f"Could not load vision prompt template from '{path}': {exc}",
            code="prompt_load_error",
        ) from exc


class VisionProvider(ABC):
    """Internal interface implemented by any vision backend (API, local, or mock)."""

    @property
    @abstractmethod
    def model_name(self) -> str:
        """Identifier of the underlying model/provider."""

    @abstractmethod
    def analyze_image(self, image: ValidatedImage, prompt: str) -> dict[str, Any]:
        """Run image analysis and return a raw JSON-like dictionary."""


class GeminiVisionProvider(VisionProvider):
    """Calls Google Gemini's multimodal REST API using Python stdlib only.

    Environment variables:
    - GEMINI_API_KEY (required for live calls)
    - GAONREACH_VISION_MODEL (optional, defaults to 'gemini-2.5-flash')
    - GAONREACH_VISION_TIMEOUT_SECONDS (optional, defaults to 30)
    """

    def __init__(
        self,
        *,
        api_key: str | None = None,
        model: str | None = None,
        timeout_seconds: float | None = None,
    ) -> None:
        self._api_key = api_key if api_key is not None else os.getenv("GEMINI_API_KEY")
        self._model = model or os.getenv("GAONREACH_VISION_MODEL", DEFAULT_GEMINI_MODEL)
        raw_timeout = os.getenv("GAONREACH_VISION_TIMEOUT_SECONDS")
        self._timeout = (
            timeout_seconds
            if timeout_seconds is not None
            else float(raw_timeout) if raw_timeout else DEFAULT_TIMEOUT_SECONDS
        )

    @property
    def model_name(self) -> str:
        return self._model

    def analyze_image(self, image: ValidatedImage, prompt: str) -> dict[str, Any]:
        if not self._api_key:
            raise VisionProviderError(
                "GEMINI_API_KEY environment variable is not set.",
                code="missing_api_key",
            )

        encoded_image = base64.b64encode(image.data).decode("ascii")
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self._model}:generateContent"
        )
        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": prompt},
                        {
                            "inline_data": {
                                "mime_type": image.mime_type,
                                "data": encoded_image,
                            }
                        },
                    ]
                }
            ],
            "generationConfig": {
                "temperature": 0.1,
                "responseMimeType": "application/json",
            },
        }

        req = urllib_request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": self._api_key,
            },
            method="POST",
        )

        try:
            with urllib_request.urlopen(req, timeout=self._timeout) as resp:
                raw_body = resp.read().decode("utf-8")
        except urllib_error.HTTPError as exc:
            raise VisionProviderError(
                f"Gemini API returned HTTP {exc.code}: {exc.reason}",
                code="api_http_error",
            ) from exc
        except (urllib_error.URLError, TimeoutError, OSError) as exc:
            raise VisionProviderError(
                f"Failed to reach Gemini API: {exc}",
                code="api_network_error",
            ) from exc

        try:
            envelope = json.loads(raw_body)
            text = envelope["candidates"][0]["content"]["parts"][0]["text"]
            parsed = json.loads(text)
        except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
            raise VisionProviderError(
                f"Gemini API returned an unexpected or malformed JSON response: {exc}",
                code="malformed_response",
            ) from exc

        if not isinstance(parsed, dict):
            raise VisionProviderError(
                "Gemini API response JSON must be an object.",
                code="malformed_response",
            )

        return parsed
