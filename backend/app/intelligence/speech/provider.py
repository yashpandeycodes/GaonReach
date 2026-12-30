"""Speech-to-text provider abstraction and Gemini audio REST adapter.

API keys are read only from environment variables and never hardcoded.
No raw audio or transcript content is logged by this module.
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
from ..schemas import LanguageCode
from .validation import ValidatedAudio

DEFAULT_SPEECH_MODEL = "gemini-3-flash-preview"
DEFAULT_TIMEOUT_SECONDS = 45.0
DEFAULT_PROMPT_PATH = (
    Path(__file__).resolve().parents[1] / "prompts" / "road_report_speech.txt"
)


class SpeechProviderError(IntelligenceModuleError):
    """Raised when the speech service/API fails or returns malformed data."""

    def __init__(self, message: str, *, code: str = "speech_provider_error") -> None:
        super().__init__(message, module="speech", code=code)


def load_speech_prompt(prompt_path: Path | None = None) -> str:
    """Load the speech transcription prompt template from disk."""
    path = prompt_path or DEFAULT_PROMPT_PATH
    try:
        return path.read_text(encoding="utf-8").strip()
    except OSError as exc:
        raise SpeechProviderError(
            f"Could not load speech prompt template: {exc}",
            code="prompt_load_error",
        ) from exc


class SpeechProvider(ABC):
    """Internal interface implemented by any STT backend (API, local, or mock)."""

    @property
    @abstractmethod
    def model_name(self) -> str:
        """Identifier of the underlying speech model/service."""

    @abstractmethod
    def transcribe_audio(
        self,
        audio: ValidatedAudio,
        prompt: str,
        *,
        language_hint: LanguageCode = LanguageCode.UNKNOWN,
    ) -> dict[str, Any]:
        """Transcribe validated audio and return a raw JSON-like dictionary."""


class GeminiSpeechProvider(SpeechProvider):
    """Calls Google Gemini's multimodal REST API for audio transcription.

    Environment variables:
    - GEMINI_API_KEY (required for live calls)
    - GAONREACH_SPEECH_MODEL (optional, defaults to 'gemini-2.5-flash')
    - GAONREACH_SPEECH_TIMEOUT_SECONDS (optional, defaults to 45)
    """

    def __init__(
        self,
        *,
        api_key: str | None = None,
        model: str | None = None,
        timeout_seconds: float | None = None,
    ) -> None:
        self._api_key = api_key if api_key is not None else os.getenv("GEMINI_API_KEY")
        self._model = model or os.getenv("GAONREACH_SPEECH_MODEL", DEFAULT_SPEECH_MODEL)
        raw_timeout = os.getenv("GAONREACH_SPEECH_TIMEOUT_SECONDS")
        self._timeout = (
            timeout_seconds
            if timeout_seconds is not None
            else float(raw_timeout) if raw_timeout else DEFAULT_TIMEOUT_SECONDS
        )

    @property
    def model_name(self) -> str:
        return self._model

    def transcribe_audio(
        self,
        audio: ValidatedAudio,
        prompt: str,
        *,
        language_hint: LanguageCode = LanguageCode.UNKNOWN,
    ) -> dict[str, Any]:
        if not self._api_key:
            raise SpeechProviderError(
                "GEMINI_API_KEY environment variable is not set.",
                code="missing_api_key",
            )

        effective_prompt = prompt
        if language_hint != LanguageCode.UNKNOWN:
            effective_prompt = f"{prompt}\n\nSpeaker language hint: {language_hint.value}"

        encoded_audio = base64.b64encode(audio.data).decode("ascii")
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self._model}:generateContent"
        )
        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": effective_prompt},
                        {
                            "inline_data": {
                                "mime_type": audio.mime_type,
                                "data": encoded_audio,
                            }
                        },
                    ]
                }
            ],
            "generationConfig": {
                "temperature": 0.0,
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
            raise SpeechProviderError(
                f"Gemini speech API returned HTTP {exc.code}: {exc.reason}",
                code="api_http_error",
            ) from exc
        except (urllib_error.URLError, TimeoutError, OSError) as exc:
            raise SpeechProviderError(
                f"Failed to reach Gemini speech API: {exc}",
                code="api_network_error",
            ) from exc

        try:
            envelope = json.loads(raw_body)
            text = envelope["candidates"][0]["content"]["parts"][0]["text"]
            parsed = json.loads(text)
        except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
            raise SpeechProviderError(
                f"Gemini speech API returned an unexpected or malformed JSON response: {exc}",
                code="malformed_response",
            ) from exc

        if not isinstance(parsed, dict):
            raise SpeechProviderError(
                "Gemini speech API response JSON must be an object.",
                code="malformed_response",
            )

        return parsed
