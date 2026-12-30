"""Image validation helpers for GaonReach computer vision."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ..interfaces import IntelligenceModuleError

ALLOWED_EXTENSIONS: dict[str, str] = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}

DEFAULT_MAX_IMAGE_BYTES = 10 * 1024 * 1024  # 10 MB


class ImageValidationError(IntelligenceModuleError):
    """Raised when an input image is missing, unsupported, oversized, or corrupted."""

    def __init__(self, message: str, *, code: str = "invalid_image") -> None:
        super().__init__(message, module="vision", code=code)


@dataclass(frozen=True)
class ValidatedImage:
    """Validated image payload ready for a vision provider."""

    path: Path
    mime_type: str
    size_bytes: int
    data: bytes


def _detect_mime_from_magic_bytes(data: bytes) -> str | None:
    """Identify image MIME type from file header bytes.

    Checking magic bytes prevents renamed text/corrupted files from passing
    just because they end in '.jpg' or '.png'.
    """
    if len(data) >= 3 and data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if len(data) >= 8 and data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def validate_image_file(
    image_path: str | Path,
    *,
    max_bytes: int = DEFAULT_MAX_IMAGE_BYTES,
) -> ValidatedImage:
    """Validate that an image file exists, is supported, non-empty, and intact."""
    path = Path(image_path)

    if not path.exists() or not path.is_file():
        raise ImageValidationError(
            f"Image file not found: {path}",
            code="image_not_found",
        )

    suffix = path.suffix.lower()
    expected_mime = ALLOWED_EXTENSIONS.get(suffix)
    if expected_mime is None:
        supported = ", ".join(sorted(ALLOWED_EXTENSIONS))
        raise ImageValidationError(
            f"Unsupported image file type '{suffix or '<none>'}'. Supported types: {supported}.",
            code="unsupported_file_type",
        )

    size_bytes = path.stat().st_size
    if size_bytes == 0:
        raise ImageValidationError(
            f"Image file is empty: {path}",
            code="empty_image",
        )

    if size_bytes > max_bytes:
        raise ImageValidationError(
            f"Image file exceeds maximum allowed size of {max_bytes} bytes (got {size_bytes} bytes).",
            code="image_too_large",
        )

    try:
        data = path.read_bytes()
    except OSError as exc:
        raise ImageValidationError(
            f"Could not read image file '{path}': {exc}",
            code="image_read_error",
        ) from exc

    detected_mime = _detect_mime_from_magic_bytes(data)
    if detected_mime is None:
        raise ImageValidationError(
            f"Image file appears corrupted or does not match a valid image header: {path}",
            code="corrupted_image",
        )

    if detected_mime != expected_mime:
        raise ImageValidationError(
            f"File extension '{suffix}' ({expected_mime}) does not match actual image header ({detected_mime}).",
            code="mime_mismatch",
        )

    return ValidatedImage(
        path=path,
        mime_type=detected_mime,
        size_bytes=size_bytes,
        data=data,
    )
