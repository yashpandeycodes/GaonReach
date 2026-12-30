"""Asynchronous Supabase Auth access-token verification client."""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from typing import Any

import httpx

from app.core.config import Settings
from app.core.exceptions import (
    AppError,
    ErrorCode,
    ServiceUnavailableError,
    UnauthenticatedError,
)
from app.core.logging import LOGGER_NAME

logger = logging.getLogger(LOGGER_NAME)


@dataclass(frozen=True, slots=True)
class VerifiedSupabaseIdentity:
    """Verified identity extracted strictly from Supabase Auth /auth/v1/user."""

    user_id: uuid.UUID
    email: str
    email_confirmed: bool
    is_anonymous: bool
    display_name_candidate: str | None = None
    preferred_language_hint: str | None = None


def _extract_upstream_error_indicators(response: httpx.Response) -> str:
    """Read normalized lowercase error indicators from upstream JSON without logging secrets."""
    try:
        body = response.json()
    except Exception:
        return ""
    if not isinstance(body, dict):
        return ""
    parts: list[str] = []
    for key in ("error_code", "error", "msg", "message", "error_description"):
        val = body.get(key)
        if isinstance(val, str) and val.strip():
            parts.append(val.strip().lower())
    return " | ".join(parts)


class SupabaseAuthClient:
    """Application-scoped async client verifying Supabase user Bearer tokens server-side."""

    def __init__(
        self,
        settings: Settings,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._settings = settings
        self._client: httpx.AsyncClient | None = None

        if settings.is_auth_configured:
            assert settings.supabase_url is not None
            base_origin = str(settings.supabase_url).rstrip("/")
            timeout_s = float(settings.auth_request_timeout)
            self._user_endpoint = f"{base_origin}/auth/v1/user"
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(
                    connect=timeout_s,
                    read=timeout_s,
                    write=timeout_s,
                    pool=timeout_s,
                ),
                verify=True,
                follow_redirects=False,
                headers={"Accept": "application/json"},
                transport=transport,
            )
        else:
            self._user_endpoint = ""

    @property
    def is_configured(self) -> bool:
        """Return True when Supabase Auth verification endpoint and publishable key are set."""
        return self._client is not None and bool(self._user_endpoint)

    async def aclose(self) -> None:
        """Close the managed AsyncClient cleanly during application shutdown."""
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    async def verify_access_token(self, token: str) -> VerifiedSupabaseIdentity:
        """Verify a Bearer access token with Supabase Auth and return verified identity."""
        if not self.is_configured or self._client is None or self._settings.supabase_publishable_key is None:
            raise ServiceUnavailableError(
                "Authentication service is not configured.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            )

        headers = {
            "apikey": self._settings.supabase_publishable_key.get_secret_value(),
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
        }

        try:
            response = await self._client.get(self._user_endpoint, headers=headers)
        except httpx.TimeoutException:
            logger.warning(
                "Supabase Auth token verification timed out",
                extra={"event": "supabase_auth_timeout"},
            )
            raise ServiceUnavailableError(
                "Authentication verification timed out.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            ) from None
        except httpx.RequestError as exc:
            logger.warning(
                "Supabase Auth network request failed",
                extra={"event": "supabase_auth_unavailable", "error_type": type(exc).__name__},
            )
            raise ServiceUnavailableError(
                "Authentication service is temporarily unavailable.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            ) from None

        status = response.status_code
        if 300 <= status < 400:
            raise ServiceUnavailableError(
                "Authentication service returned an unexpected redirect.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            )

        if status == 429:
            raise AppError(
                code=ErrorCode.RATE_LIMITED,
                message="Authentication rate limit exceeded. Please try again shortly.",
                status_code=429,
            )

        if status in (401, 403):
            indicators = _extract_upstream_error_indicators(response)
            if (
                "invalid api key" in indicators
                or "no api key" in indicators
                or "invalid_apikey" in indicators
            ):
                logger.error(
                    "Supabase Auth rejected configured server publishable key",
                    extra={"event": "supabase_auth_bad_apikey", "status_code": status},
                )
                raise ServiceUnavailableError(
                    "Authentication service configuration is invalid.",
                    code=ErrorCode.DATABASE_UNAVAILABLE,
                )
            if "expired" in indicators or "jwt expired" in indicators:
                raise UnauthenticatedError("Authentication token has expired.")
            if "email_not_confirmed" in indicators or "email not confirmed" in indicators:
                raise UnauthenticatedError(
                    "Email confirmation is required before accessing protected resources."
                )
            raise UnauthenticatedError("Authentication credentials are invalid or revoked.")

        if status >= 500:
            logger.warning(
                "Supabase Auth upstream error",
                extra={"event": "supabase_auth_upstream_error", "status_code": status},
            )
            raise ServiceUnavailableError(
                "Authentication service is temporarily unavailable.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            )

        if status != 200:
            raise ServiceUnavailableError(
                "Authentication service returned an unexpected response.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            )

        try:
            payload: Any = response.json()
        except Exception:
            raise ServiceUnavailableError(
                "Authentication service returned a malformed identity response.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            ) from None

        if not isinstance(payload, dict):
            raise ServiceUnavailableError(
                "Authentication service returned a malformed identity response.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            )

        raw_id = payload.get("id")
        if not isinstance(raw_id, str) or not raw_id.strip():
            raise ServiceUnavailableError(
                "Authentication service response is missing user identifier.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            )
        try:
            user_uuid = uuid.UUID(raw_id.strip())
        except ValueError:
            raise ServiceUnavailableError(
                "Authentication service response contains an invalid user identifier.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            ) from None

        is_anon = bool(payload.get("is_anonymous", False)) or payload.get("role") == "anon"
        if is_anon:
            raise UnauthenticatedError("Anonymous sessions are not permitted.")

        raw_email = payload.get("email")
        if not isinstance(raw_email, str) or "@" not in raw_email or not raw_email.strip():
            raise UnauthenticatedError(
                "Authenticated email identity is required for this endpoint."
            )

        raw_email_confirmed = payload.get("email_confirmed_at")
        email_confirmed = (
            isinstance(raw_email_confirmed, str) and bool(raw_email_confirmed.strip())
        )
        if self._settings.auth_require_confirmed_email and not email_confirmed:
            raise UnauthenticatedError(
                "Email confirmation is required before accessing protected resources."
            )

        # Extract presentation-only display name & language hints; never trust role/status claims
        user_meta = payload.get("user_metadata")
        display_candidate: str | None = None
        lang_hint: str | None = None
        if isinstance(user_meta, dict):
            for key in ("display_name", "full_name", "name"):
                val = user_meta.get(key)
                if isinstance(val, str) and val.strip():
                    display_candidate = val
                    break
            raw_lang = user_meta.get("preferred_language")
            if isinstance(raw_lang, str):
                cleaned_lang = raw_lang.strip()
                if 2 <= len(cleaned_lang) <= 16 and cleaned_lang.replace("-", "").replace("_", "").isalnum():
                    lang_hint = cleaned_lang

        return VerifiedSupabaseIdentity(
            user_id=user_uuid,
            email=raw_email.strip(),
            email_confirmed=email_confirmed,
            is_anonymous=False,
            display_name_candidate=display_candidate,
            preferred_language_hint=lang_hint,
        )
