"""Audio file validation helpers for GaonReach voice intelligence."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ..interfaces import IntelligenceModuleError

ALLOWED_AUDIO_EXTENSIONS: dict[str, str] = {
    ".wav": "audio/wav",
    ".mp3": "audio/mpeg",
    ".m4a": "audio/mp4",
    ".ogg": "audio/ogg",
    ".flac": "audio/flac",
    ".webm": "audio/webm",
}

DEFAULT_MAX_AUDIO_BYTES = 15 * 1024 * 1024  # 15 MB


class AudioValidationError(IntelligenceModuleError):
    """Raised when an input audio file is missing, unsupported, oversized, or corrupted."""

    def __init__(self, message: str, *, code: str = "invalid_audio") -> None:
        super().__init__(message, module="speech", code=code)


@dataclass(frozen=True)
class ValidatedAudio:
    """Validated audio payload ready for a speech provider.

    Audio bytes are held only in memory for transcription and are not
    persisted to disk by this module.
    """

    path: Path
    mime_type: str
    size_bytes: int
    data: bytes


def _detect_audio_mime_from_magic_bytes(data: bytes) -> str | None:
    """Identify audio MIME type from file header bytes."""
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        return "audio/wav"
    if len(data) >= 4 and data[:4] == b"fLaC":
        return "audio/flac"
    if len(data) >= 4 and data[:4] == b"OggS":
        return "audio/ogg"
    if len(data) >= 4 and data[:4] == b"\x1a\x45\xdf\xa3":
        return "audio/webm"
    if len(data) >= 8 and data[4:8] == b"ftyp":
        return "audio/mp4"
    # MP3: ID3 tag header or MPEG audio frame sync word (11 set bits)
    if len(data) >= 3 and data[:3] == b"ID3":
        return "audio/mpeg"
    if len(data) >= 2 and data[0] == 0xFF and (data[1] & 0xE0) == 0xE0:
        return "audio/mpeg"
    return None


def validate_audio_file(
    audio_path: str | Path,
    *,
    max_bytes: int = DEFAULT_MAX_AUDIO_BYTES,
) -> ValidatedAudio:
    """Validate that an audio file exists, is supported, non-empty, and intact."""
    path = Path(audio_path)

    if not path.exists() or not path.is_file():
        raise AudioValidationError(
            f"Audio file not found: {path.name}",
            code="audio_not_found",
        )

    suffix = path.suffix.lower()
    expected_mime = ALLOWED_AUDIO_EXTENSIONS.get(suffix)
    if expected_mime is None:
        supported = ", ".join(sorted(ALLOWED_AUDIO_EXTENSIONS))
        raise AudioValidationError(
            f"Unsupported audio format '{suffix or '<none>'}'. Supported formats: {supported}.",
            code="unsupported_audio_format",
        )

    size_bytes = path.stat().st_size
    if size_bytes == 0:
        raise AudioValidationError(
            f"Audio file is empty: {path.name}",
            code="empty_audio",
        )

    if size_bytes > max_bytes:
        raise AudioValidationError(
            f"Audio file exceeds maximum allowed size of {max_bytes} bytes (got {size_bytes} bytes).",
            code="audio_too_large",
        )

    try:
        data = path.read_bytes()
    except OSError as exc:
        raise AudioValidationError(
            f"Could not read audio file '{path.name}': {exc}",
            code="audio_read_error",
        ) from exc

    detected_mime = _detect_audio_mime_from_magic_bytes(data)
    if detected_mime is None:
        raise AudioValidationError(
            f"Audio file appears corrupted or does not match a valid audio header: {path.name}",
            code="corrupted_audio",
        )

    if detected_mime != expected_mime:
        raise AudioValidationError(
            f"File extension '{suffix}' ({expected_mime}) does not match actual audio header ({detected_mime}).",
            code="mime_mismatch",
        )

    return ValidatedAudio(
        path=path,
        mime_type=detected_mime,
        size_bytes=size_bytes,
        data=data,
    )
