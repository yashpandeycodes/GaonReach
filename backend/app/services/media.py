"""Private media validation, magic-byte inspection, bounded upload, and compensating cleanup."""

from __future__ import annotations

import hashlib
import logging
import uuid
from datetime import timedelta

from fastapi import UploadFile
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.core.exceptions import AppError, BadRequestError, ErrorCode, ServiceUnavailableError
from app.core.logging import LOGGER_NAME
from app.database.session import session_scope
from app.integrations.supabase_storage import SupabaseStorageClient
from app.models.enums import MediaAttachmentStatus, MediaKind
from app.repositories.report import ReportRepository
from app.schemas.common import format_utc_timestamp, utc_now
from app.schemas.reports import MAX_MEDIA_SIZE_BYTES, MediaUploadRecord
from app.services.auth import AuthenticatedUser
from app.services.village import VillageService

logger = logging.getLogger(LOGGER_NAME)

_MIME_TO_KIND_AND_EXT: dict[str, tuple[MediaKind, str]] = {
    "image/jpeg": (MediaKind.IMAGE, ".jpg"),
    "image/png": (MediaKind.IMAGE, ".png"),
    "image/webp": (MediaKind.IMAGE, ".webp"),
    "audio/wav": (MediaKind.VOICE, ".wav"),
    "audio/mpeg": (MediaKind.VOICE, ".mp3"),
    "audio/ogg": (MediaKind.VOICE, ".ogg"),
    "audio/mp4": (MediaKind.VOICE, ".m4a"),
    "audio/webm": (MediaKind.VOICE, ".webm"),
}


def detect_media_mime(data: bytes) -> str | None:
    """Detect canonical image/voice MIME type strictly from file header magic bytes."""
    if len(data) < 4:
        return None
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if len(data) >= 8 and data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        return "audio/wav"
    if data[:4] == b"OggS":
        return "audio/ogg"
    if data[:3] == b"ID3" or (data[0] == 0xFF and (data[1] & 0xE0) == 0xE0):
        return "audio/mpeg"
    if len(data) >= 12 and data[4:8] == b"ftyp":
        return "audio/mp4"
    if data[:4] == b"\x1a\x45\xdf\xa3":
        return "audio/webm"
    return None


def _unsupported_media(message: str) -> AppError:
    return AppError(
        code=ErrorCode.UNSUPPORTED_MEDIA_TYPE,
        message=message,
        status_code=415,
    )


def _file_too_large(max_bytes: int) -> AppError:
    return AppError(
        code=ErrorCode.FILE_TOO_LARGE,
        message=f"Uploaded file exceeds maximum allowed size of {max_bytes} bytes.",
        status_code=413,
    )


async def read_bounded_upload(upload: UploadFile, *, max_bytes: int = MAX_MEDIA_SIZE_BYTES) -> bytes:
    """Read multipart upload incrementally in 64 KiB chunks while strictly enforcing size limits."""
    chunk_size = 65_536
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await upload.read(chunk_size)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise _file_too_large(max_bytes)
        chunks.append(chunk)

    if total == 0:
        raise BadRequestError("Uploaded media file cannot be empty.")
    return b"".join(chunks)


class MediaService:
    """Handles two-step temporary private media uploads and safe cleanup compensation."""

    def __init__(
        self,
        *,
        settings: Settings,
        storage_client: SupabaseStorageClient,
        village_service: VillageService | None = None,
        report_repo: ReportRepository | None = None,
    ) -> None:
        self._settings = settings
        self._storage = storage_client
        self._village_service = village_service or VillageService()
        self._repo = report_repo or ReportRepository()

    async def upload_temporary_media(
        self,
        *,
        user: AuthenticatedUser,
        village_code: str,
        media_type: MediaKind,
        upload: UploadFile,
        session_factory: async_sessionmaker[AsyncSession],
    ) -> MediaUploadRecord:
        if not self._storage.is_configured:
            raise ServiceUnavailableError(
                "Private media storage service is not configured.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            )

        raw_mime = (upload.content_type or "").split(";", 1)[0].strip().lower()
        if raw_mime not in _MIME_TO_KIND_AND_EXT:
            raise _unsupported_media("Unsupported media MIME type.")

        expected_kind, canonical_ext = _MIME_TO_KIND_AND_EXT[raw_mime]
        if expected_kind != media_type:
            raise _unsupported_media(
                f"Declared content_type {raw_mime!r} does not match media_type {media_type.value!r}."
            )

        data = await read_bounded_upload(
            upload, max_bytes=min(self._settings.media_max_size_bytes, MAX_MEDIA_SIZE_BYTES)
        )

        detected_mime = detect_media_mime(data)
        if detected_mime is None or detected_mime != raw_mime:
            raise _unsupported_media(
                "Uploaded file signature does not match declared media format."
            )

        # Resolve village first cleanly without holding a transaction open during storage upload
        async with session_scope(session_factory) as db_session:
            village = await self._village_service.get_village_identity_or_404(
                db_session, village_code
            )

        media_id = uuid.uuid4()
        object_path = f"temp/{village.village_code}/{user.user_id}/{media_id}{canonical_ext}"
        sha256_hex = hashlib.sha256(data).hexdigest()

        await self._storage.upload_object(
            object_path=object_path,
            data=data,
            content_type=raw_mime,
        )

        now_ts = utc_now()
        expires_at = now_ts + timedelta(seconds=int(self._settings.media_upload_ttl_seconds))

        try:
            async with session_scope(session_factory) as db_session:
                db_record = await self._repo.create_media_record(
                    db_session,
                    media_id=media_id,
                    uploaded_by=user.user_id,
                    village_id=village.id,
                    media_type=media_type.value,
                    mime_type=raw_mime,
                    storage_bucket=self._storage.bucket,
                    storage_object_path=object_path,
                    size_bytes=len(data),
                    uploaded_at=now_ts,
                    expires_at=expires_at,
                    media_metadata={"sha256": sha256_hex, "ownership_scope": "uploader_only"},
                )
        except Exception:
            # Reconcile if commit outcome was ambiguous before compensating deletion;
            # never delete the storage object unless the DB record is confirmed absent.
            persisted: bool | None = None
            try:
                async with session_scope(session_factory) as check_session:
                    persisted = await self._repo.media_record_exists(check_session, media_id)
            except Exception:
                persisted = None

            if persisted is False:
                deleted = await self._storage.delete_object(object_path=object_path)
                if not deleted:
                    logger.warning(
                        "Failed compensating storage cleanup after DB persistence error",
                        extra={"event": "media_orphan_cleanup_needed"},
                    )
            elif persisted is None:
                logger.warning(
                    "Skipped storage cleanup because DB commit reconciliation was ambiguous",
                    extra={"event": "media_orphan_reconciliation_ambiguous"},
                )
            raise

        signed = await self._storage.create_signed_url(
            object_path=db_record.storage_object_path,
            expires_in_seconds=int(self._settings.media_signed_url_ttl_seconds),
        )
        signed_url, signed_expires = signed if signed is not None else (None, None)

        return MediaUploadRecord(
            media_id=db_record.id,
            media_type=MediaKind(db_record.media_type),
            content_type=db_record.mime_type,  # type: ignore[arg-type]
            size_bytes=db_record.size_bytes,
            ownership_scope="uploader_only",
            attachment_status=MediaAttachmentStatus(db_record.attachment_status),
            expires_at=format_utc_timestamp(db_record.expires_at),
            signed_preview_url=signed_url,
            signed_url_expires_at=(
                format_utc_timestamp(signed_expires) if signed_expires is not None else None
            ),
            uploaded_by=db_record.uploaded_by,
            uploaded_at=format_utc_timestamp(db_record.uploaded_at),
        )
