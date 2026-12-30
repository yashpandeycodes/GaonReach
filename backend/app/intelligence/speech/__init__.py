"""Voice intelligence and speech-to-text module."""

from .provider import (
    DEFAULT_SPEECH_MODEL,
    GeminiSpeechProvider,
    SpeechProvider,
    SpeechProviderError,
    load_speech_prompt,
)
from .transcriber import LOW_CONFIDENCE_THRESHOLD, RoadSpeechTranscriber
from .validation import (
    ALLOWED_AUDIO_EXTENSIONS,
    DEFAULT_MAX_AUDIO_BYTES,
    AudioValidationError,
    ValidatedAudio,
    validate_audio_file,
)

__all__ = [
    "RoadSpeechTranscriber",
    "LOW_CONFIDENCE_THRESHOLD",
    "SpeechProvider",
    "GeminiSpeechProvider",
    "SpeechProviderError",
    "DEFAULT_SPEECH_MODEL",
    "load_speech_prompt",
    "ValidatedAudio",
    "AudioValidationError",
    "ALLOWED_AUDIO_EXTENSIONS",
    "DEFAULT_MAX_AUDIO_BYTES",
    "validate_audio_file",
]
