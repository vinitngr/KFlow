from __future__ import annotations

import json
import logging
import sys
import time
from datetime import datetime, timezone
from typing import Any

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from kflow_api.plugins.errors import request_id_for

LOGGER_NAME = "kflow"
_CONFIGURED = False

REDACTED = "***"
# Substrings that mark a log key as sensitive. Matched case-insensitively.
SENSITIVE_KEY_PARTS = (
    "password",
    "token",
    "secret",
    "authorization",
    "api_key",
    "apikey",
    "cookie",
    "credential",
    "signature",
)

# Standard LogRecord attributes; everything else on a record is structured data.
_RESERVED_ATTRS = frozenset(
    {
        "name",
        "msg",
        "args",
        "levelname",
        "levelno",
        "pathname",
        "filename",
        "module",
        "exc_info",
        "exc_text",
        "stack_info",
        "lineno",
        "funcName",
        "created",
        "msecs",
        "relativeCreated",
        "thread",
        "threadName",
        "processName",
        "process",
        "taskName",
        "message",
        "asctime",
    }
)


def is_sensitive_key(key: str) -> bool:
    lowered = key.lower()
    return any(part in lowered for part in SENSITIVE_KEY_PARTS)


def redact(value: Any) -> Any:
    """Recursively mask values under sensitive keys before they reach logs."""
    if isinstance(value, dict):
        return {
            key: (REDACTED if is_sensitive_key(key) else redact(item))
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [redact(item) for item in value]
    return value


class JsonFormatter(logging.Formatter):
    """One JSON object per line: ts, level, logger, message, structured extras."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info:
            payload["exc_info"] = self.formatException(record.exc_info)
        for key, value in record.__dict__.items():
            if key in _RESERVED_ATTRS or key.startswith("_"):
                continue
            if is_sensitive_key(key):
                payload[key] = REDACTED
            elif isinstance(value, (dict, list)):
                payload[key] = redact(value)
            else:
                payload[key] = value
        return json.dumps(payload, ensure_ascii=False, default=str)


class DevFormatter(logging.Formatter):
    """Human-readable single line for local development.

    Example:
        18:45:59 INFO  kflow: request completed method=GET path=/health status=200 duration_ms=15.5
    """

    def __init__(self) -> None:
        super().__init__()
        self.use_colors = sys.stdout.isatty()

    def format(self, record: logging.LogRecord) -> str:
        ts = datetime.now(timezone.utc).strftime("%H:%M:%S")
        level = record.levelname.ljust(5)
        extras = {
            key: value
            for key, value in record.__dict__.items()
            if key not in _RESERVED_ATTRS and not key.startswith("_")
        }
        dim = "\x1b[90m" if self.use_colors else ""
        reset = "\x1b[0m" if self.use_colors else ""
        bold = "\x1b[1m" if self.use_colors else ""
        if self.use_colors:
            level_color = _LEVEL_COLORS.get(record.levelno, "")
            pieces = [f"{dim}{ts}{reset} {level_color}{level}{reset} {bold}{record.name}{reset} {record.getMessage()}"]
        else:
            pieces = [f"{ts} {level} {record.name}: {record.getMessage()}"]
        for key in sorted(extras):
            value = extras[key]
            if is_sensitive_key(key):
                value = REDACTED
            elif isinstance(value, (dict, list)):
                value = redact(value)
            rendered = value if isinstance(value, (str, int, float, bool)) else json.dumps(value, default=str)
            pieces.append(f"{dim}{key}={rendered}{reset}")
        line = " ".join(pieces)
        if record.exc_info:
            line = f"{line}\n{self.formatException(record.exc_info)}"
        return line


_LEVEL_COLORS = {
    logging.DEBUG: "\x1b[90m",
    logging.INFO: "\x1b[36m",
    logging.WARNING: "\x1b[33m",
    logging.ERROR: "\x1b[31m",
    logging.CRITICAL: "\x1b[1;31m",
}


def configure_logging(level: str = "INFO", fmt: str = "dev") -> None:
    """Attach the structured handler exactly once and silence plain access logs.

    Uvicorn's default access logger emits an unstructured line per request; our
    RequestLoggingMiddleware already logs every request, so the plain one is
    demoted instead of disabled outright.
    """
    global _CONFIGURED
    logger = logging.getLogger(LOGGER_NAME)
    if not _CONFIGURED:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(DevFormatter() if fmt == "dev" else JsonFormatter())
        logger.addHandler(handler)
        logger.propagate = False
        # Our request middleware owns request logging now.
        logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
        _CONFIGURED = True
    logger.setLevel(level.upper())


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """One log line per request: method, path, status, duration.

    Noisy liveness paths (e.g. /health) log at DEBUG so INFO stays readable;
    failures always log at ERROR regardless.
    """

    NOISY_PATHS = frozenset({"/health"})

    def __init__(self, app: Any) -> None:
        super().__init__(app)
        self.logger = logging.getLogger(LOGGER_NAME)

    async def dispatch(self, request: Request, call_next: Any) -> Response:
        started = time.perf_counter()
        request_body: Any = None
        if request.method in {"POST", "PUT", "PATCH"} and request.url.path.startswith("/api/tools/"):
            try:
                request_body = await request.json()
            except Exception:
                request_body = None
        extras = {
            "event": "http_request",
            "request_id": request_id_for(request),
            "method": request.method,
            "path": request.url.path,  # path only; query strings can carry tokens
        }
        if request_body is not None:
            extras["request_body"] = request_body
        try:
            response = await call_next(request)
        except Exception:
            self.logger.error(
                "request failed with an unhandled exception",
                extra={**extras, "duration_ms": _duration_ms(started)},
                exc_info=True,
            )
            raise
        response_body: Any = None
        if request.url.path.startswith("/api/tools/"):
            try:
                raw = b""
                async for chunk in response.body_iterator:
                    raw += chunk
                try:
                    response_body = json.loads(raw)
                except Exception:
                    response_body = raw.decode("utf-8", errors="replace")[:2000]
                response = Response(
                    content=raw,
                    status_code=response.status_code,
                    headers=dict(response.headers),
                    media_type=response.media_type,
                    background=response.background,
                )
            except Exception:
                response_body = None
        level = logging.DEBUG if request.url.path in self.NOISY_PATHS else logging.INFO
        if response_body is not None:
            extras["response_body"] = response_body
        self.logger.log(
            level,
            "request completed",
            extra={
                **extras,
                "request_id": request_id_for(request),
                "status": response.status_code,
                "duration_ms": _duration_ms(started),
            },
        )
        return response


def _duration_ms(started: float) -> float:
    return round((time.perf_counter() - started) * 1000, 1)
