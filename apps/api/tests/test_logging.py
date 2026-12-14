from __future__ import annotations

import json
import logging
import re

from kflow_api.plugins.logging import (
    LOGGER_NAME,
    DevFormatter,
    JsonFormatter,
    configure_logging,
    is_sensitive_key,
    redact,
)


def _record_with(extra: dict[str, object], msg: str = "hello") -> logging.LogRecord:
    record = logging.LogRecord(
        name="kflow.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg=msg,
        args=(),
        exc_info=None,
    )
    for key, value in extra.items():
        setattr(record, key, value)
    return record


def test_redact_masks_sensitive_keys_at_any_depth() -> None:
    value = {
        "email": "a@example.com",
        "password": "hunter2",
        "nested": {"apiToken": "abc", "keep": 1, "list": [{"secret": "s", "ok": True}]},
    }
    assert redact(value) == {
        "email": "a@example.com",
        "password": "***",
        "nested": {"apiToken": "***", "keep": 1, "list": [{"secret": "***", "ok": True}]},
    }


def test_is_sensitive_key() -> None:
    assert is_sensitive_key("password")
    assert is_sensitive_key("resetToken")
    assert is_sensitive_key("AUTHORIZATION")
    assert not is_sensitive_key("email")
    assert not is_sensitive_key("user_id")


def test_json_formatter_outputs_one_json_line() -> None:
    formatter = JsonFormatter()
    record = _record_with({"request_id": "req_123", "password": "hunter2"}, msg="request completed")
    line = formatter.format(record)
    payload = json.loads(line)

    assert payload["message"] == "request completed"
    assert payload["level"] == "INFO"
    assert payload["logger"] == "kflow.test"
    assert payload["request_id"] == "req_123"
    assert payload["password"] == "***"
    assert payload["ts"].endswith("Z")


def test_json_formatter_includes_exception() -> None:
    formatter = JsonFormatter()
    try:
        raise RuntimeError("boom")
    except RuntimeError:
        import sys

        record = _record_with({})
        record.exc_info = sys.exc_info()
        payload = json.loads(formatter.format(record))
    assert "RuntimeError: boom" in payload["exc_info"]


def test_configure_logging_is_idempotent(monkeypatch) -> None:
    import kflow_api.plugins.logging as logging_plugin

    logger = logging.getLogger(LOGGER_NAME)
    original_handlers = list(logger.handlers)
    try:
        for handler in original_handlers:
            logger.removeHandler(handler)
        monkeypatch.setattr(logging_plugin, "_CONFIGURED", False)

        configure_logging("DEBUG", "json")
        configure_logging("INFO", "json")

        assert len([h for h in logger.handlers if isinstance(h.formatter, JsonFormatter)]) == 1
        assert logger.level == logging.INFO
        assert logger.propagate is False
    finally:
        for handler in list(logger.handlers):
            logger.removeHandler(handler)
        for handler in original_handlers:
            logger.addHandler(handler)


def test_dev_formatter_is_readable() -> None:
    formatter = DevFormatter()
    formatter.use_colors = False
    record = _record_with(
        {"request_id": "req_123", "method": "GET", "path": "/health", "status": 200},
        msg="request completed",
    )
    line = formatter.format(record)
    assert re.match(r"^\d{2}:\d{2}:\d{2} INFO  kflow.test: request completed", line)
    assert "request_id=req_123" in line
    assert "path=/health" in line


def test_dev_formatter_redacts() -> None:
    formatter = DevFormatter()
    formatter.use_colors = False
    record = _record_with({"password": "hunter2", "email": "a@example.com"})
    line = formatter.format(record)
    assert "hunter2" not in line
    assert "password=***" in line
    assert "email=a@example.com" in line
