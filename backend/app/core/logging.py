"""Lightweight structured JSON logging with request-ID correlation and sanitization."""

from __future__ import annotations

import json
import logging
import re
from contextvars import ContextVar
from datetime import datetime, timezone
from typing import Any

LOGGER_NAME = "gaonreach"
request_id_ctx: ContextVar[str | None] = ContextVar("gaonreach_request_id", default=None)

_CONTROL_CHARS_RE = re.compile(r"[\r\n\t\x00-\x1f\x7f]+")


def sanitize_log_value(value: Any, *, max_length: int = 512) -> str:
    """Strip control/newline characters so client inputs cannot forge log lines."""
    text = str(value)
    cleaned = _CONTROL_CHARS_RE.sub(" ", text).strip()
    if len(cleaned) > max_length:
        return cleaned[:max_length] + "..."
    return cleaned


class StructuredJsonFormatter(logging.Formatter):
    """Formats log records as single-line UTC JSON objects."""

    def format(self, record: logging.LogRecord) -> str:
        timestamp = datetime.fromtimestamp(record.created, tz=timezone.utc).strftime(
            "%Y-%m-%dT%H:%M:%S.%fZ"
        )
        payload: dict[str, Any] = {
            "timestamp": timestamp,
            "level": record.levelname,
            "logger": record.name,
            "message": sanitize_log_value(record.getMessage(), max_length=1024),
        }
        req_id = getattr(record, "request_id", None) or request_id_ctx.get()
        if req_id is not None:
            payload["request_id"] = sanitize_log_value(req_id, max_length=128)
        for field in ("method", "path", "status_code", "duration_ms", "event"):
            val = getattr(record, field, None)
            if val is not None:
                payload[field] = (
                    sanitize_log_value(val, max_length=256)
                    if isinstance(val, str)
                    else val
                )
        return json.dumps(payload, ensure_ascii=False)


def configure_logging(log_level: str = "INFO") -> logging.Logger:
    """Configure the application logger idempotently without duplicating handlers."""
    logger = logging.getLogger(LOGGER_NAME)
    level = getattr(logging, log_level.upper(), logging.INFO)
    logger.setLevel(level)
    logger.propagate = False

    if not any(getattr(h, "_gaonreach_handler", False) for h in logger.handlers):
        handler = logging.StreamHandler()
        handler.setFormatter(StructuredJsonFormatter())
        handler._gaonreach_handler = True  # type: ignore[attr-defined]
        logger.addHandler(handler)

    for handler in logger.handlers:
        handler.setLevel(level)

    return logger
