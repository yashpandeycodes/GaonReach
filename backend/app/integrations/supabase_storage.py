"""Asynchronous private Supabase Storage adapter for temporary uploads and signed URLs."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from urllib.parse import quote

import httpx

from app.core.config import Settings
from app.core.exceptions import ConflictError, ErrorCode, ServiceUnavailableError
from app.core.logging import LOGGER_NAME
from app.schemas.common import utc_now

logger = logging.getLogger(LOGGER_NAME)


def _sanitize_object_path(object_path: str) -> str:
    """Ensure server-generated object path is relative, normalized, and free of traversal."""
    cleaned = object_path.strip().lstrip("/")
    if not cleaned or ".." in cleaned.split("/") or "\\" in cleaned:
        raise ValueError("Invalid storage object path.")
    return "/".join(quote(part, safe="-_.~") for part in cleaned.split("/"))


class SupabaseStorageClient:
    """Bounded async HTTP adapter communicating with private Supabase Storage buckets."""

    def __init__(
        self,
        settings: Settings,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._settings = settings
        self._bucket = settings.supabase_storage_bucket
        self._client: httpx.AsyncClient | None = None

        if settings.is_storage_configured and settings.supabase_url is not None:
            self._base_origin = str(settings.supabase_url).rstrip("/")
            self._storage_base = f"{self._base_origin}/storage/v1"
            timeout_s = float(settings.storage_request_timeout)
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(
                    connect=timeout_s,
                    read=timeout_s,
                    write=timeout_s,
                    pool=timeout_s,
                ),
                verify=True,
                follow_redirects=False,
                transport=transport,
            )
        else:
            self._base_origin = ""
            self._storage_base = ""

    @property
    def is_configured(self) -> bool:
        """Return True when Supabase Storage URL, secret key, and bucket are configured."""
        return self._client is not None and bool(self._storage_base)

    @property
    def bucket(self) -> str:
        """Configured private storage bucket name."""
        return self._bucket

    async def aclose(self) -> None:
        """Close the underlying AsyncClient during application shutdown."""
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    def _service_headers(self, *, content_type: str | None = None) -> dict[str, str]:
        assert self._settings.supabase_secret_key is not None
        secret = self._settings.supabase_secret_key.get_secret_value().strip()
        headers: dict[str, str] = {
            "apikey": secret,
            "Accept": "application/json",
        }
        # Only attach Bearer when key is a legacy 3-part JWT; never send sb_secret_* as a JWT
        if secret.startswith("eyJ") and secret.count(".") == 2:
            headers["Authorization"] = f"Bearer {secret}"
        if content_type is not None:
            headers["Content-Type"] = content_type
        return headers

    def _require_ready(self) -> httpx.AsyncClient:
        if not self.is_configured or self._client is None or self._settings.supabase_secret_key is None:
            raise ServiceUnavailableError(
                "Private media storage service is not configured.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            )
        return self._client

    async def upload_object(
        self,
        *,
        object_path: str,
        data: bytes,
        content_type: str,
    ) -> None:
        """Upload raw validated bytes to the private bucket without permitting overwrites."""
        client = self._require_ready()
        encoded_path = _sanitize_object_path(object_path)
        encoded_bucket = quote(self._bucket, safe="-_.~")
        url = f"{self._storage_base}/object/{encoded_bucket}/{encoded_path}"

        headers = self._service_headers(content_type=content_type)
        headers["x-upsert"] = "false"

        try:
            resp = await client.post(url, headers=headers, content=data)
        except httpx.TimeoutException:
            logger.warning(
                "Supabase Storage upload timed out",
                extra={"event": "supabase_storage_timeout"},
            )
            raise ServiceUnavailableError(
                "Media storage upload timed out.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            ) from None
        except httpx.RequestError as exc:
            logger.warning(
                "Supabase Storage upload network failure",
                extra={"event": "supabase_storage_unavailable", "error_type": type(exc).__name__},
            )
            raise ServiceUnavailableError(
                "Media storage service is temporarily unavailable.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            ) from None

        if resp.status_code == 409:
            raise ConflictError("Storage object already exists and cannot be overwritten.")
        if resp.status_code not in (200, 201):
            logger.warning(
                "Supabase Storage rejected upload",
                extra={"event": "supabase_storage_upload_error", "status_code": resp.status_code},
            )
            raise ServiceUnavailableError(
                "Media storage service failed to store the uploaded file.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            )

    async def delete_object(self, *, object_path: str) -> bool:
        """Best-effort compensating deletion of a newly uploaded storage object."""
        if not self.is_configured or self._client is None or self._settings.supabase_secret_key is None:
            return False
        try:
            clean_path = object_path.strip().lstrip("/")
            encoded_bucket = quote(self._bucket, safe="-_.~")
            url = f"{self._storage_base}/object/{encoded_bucket}"
            resp = await self._client.request(
                "DELETE",
                url,
                headers=self._service_headers(content_type="application/json"),
                json={"prefixes": [clean_path]},
            )
            return resp.status_code in (200, 204)
        except Exception as exc:
            logger.warning(
                "Compensating storage object cleanup failed",
                extra={"event": "supabase_storage_cleanup_failed", "error_type": type(exc).__name__},
            )
            return False

    async def create_signed_url(
        self,
        *,
        object_path: str,
        expires_in_seconds: int,
    ) -> tuple[str, datetime] | None:
        """Request a short-lived signed read URL for an authorized storage object."""
        if not self.is_configured or self._client is None or self._settings.supabase_secret_key is None:
            return None

        encoded_path = _sanitize_object_path(object_path)
        encoded_bucket = quote(self._bucket, safe="-_.~")
        url = f"{self._storage_base}/object/sign/{encoded_bucket}/{encoded_path}"

        try:
            resp = await self._client.post(
                url,
                headers=self._service_headers(content_type="application/json"),
                json={"expiresIn": int(expires_in_seconds)},
            )
        except (httpx.TimeoutException, httpx.RequestError) as exc:
            logger.warning(
                "Failed to sign Supabase Storage URL",
                extra={"event": "supabase_storage_sign_failed", "error_type": type(exc).__name__},
            )
            return None

        if resp.status_code != 200:
            return None

        try:
            payload = resp.json()
        except Exception:
            return None
        if not isinstance(payload, dict):
            return None

        raw_signed = payload.get("signedURL") or payload.get("signedUrl")
        if not isinstance(raw_signed, str) or not raw_signed.strip():
            return None

        cleaned_url = raw_signed.strip()
        if cleaned_url.startswith("https://") or cleaned_url.startswith("http://"):
            full_url = cleaned_url
        elif cleaned_url.startswith("/storage/v1/"):
            full_url = f"{self._base_origin}{cleaned_url}"
        elif cleaned_url.startswith("/"):
            full_url = f"{self._storage_base}{cleaned_url}"
        else:
            full_url = f"{self._storage_base}/{cleaned_url}"

        return full_url, utc_now() + timedelta(seconds=int(expires_in_seconds))

    async def download_object(
        self,
        *,
        object_path: str,
        max_bytes: int,
    ) -> bytes:
        """Download raw private media bytes with strict size enforcement."""
        client = self._require_ready()
        encoded_path = _sanitize_object_path(object_path)
        encoded_bucket = quote(self._bucket, safe="-_.~")
        url = f"{self._storage_base}/object/{encoded_bucket}/{encoded_path}"

        headers = self._service_headers()
        chunks: list[bytes] = []
        total = 0
        try:
            async with client.stream("GET", url, headers=headers) as resp:
                if resp.status_code == 404:
                    raise ServiceUnavailableError(
                        "Stored media object could not be retrieved from private storage.",
                        code=ErrorCode.DATABASE_UNAVAILABLE,
                    )
                if resp.status_code != 200:
                    logger.warning(
                        "Supabase Storage rejected private download",
                        extra={"event": "supabase_storage_download_error", "status_code": resp.status_code},
                    )
                    raise ServiceUnavailableError(
                        "Media storage service failed to retrieve the file.",
                        code=ErrorCode.DATABASE_UNAVAILABLE,
                    )
                async for chunk in resp.aiter_bytes(chunk_size=65_536):
                    if not chunk:
                        continue
                    total += len(chunk)
                    if total > max_bytes:
                        raise ServiceUnavailableError(
                            "Stored media file exceeds maximum supported size.",
                            code=ErrorCode.FILE_TOO_LARGE,
                        )
                    chunks.append(chunk)
        except ServiceUnavailableError:
            raise
        except httpx.TimeoutException:
            logger.warning(
                "Supabase Storage download timed out",
                extra={"event": "supabase_storage_download_timeout"},
            )
            raise ServiceUnavailableError(
                "Media storage retrieval timed out.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            ) from None
        except httpx.RequestError as exc:
            logger.warning(
                "Supabase Storage download network failure",
                extra={"event": "supabase_storage_download_unavailable", "error_type": type(exc).__name__},
            )
            raise ServiceUnavailableError(
                "Media storage service is temporarily unavailable.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            ) from None

        if total == 0:
            raise ServiceUnavailableError(
                "Retrieved media object was empty.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            )
        return b"".join(chunks)
