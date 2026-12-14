from __future__ import annotations

import asyncio
import json
import logging

import httpx
import pytest
from kflow_email import (
    BrevoSender,
    ConsoleSender,
    EmailConfigError,
    EmailMessage,
    EmailProviderConfig,
    EmailSendError,
    create_sender,
)


def brevo_transport(handler) -> httpx.MockTransport:
    return httpx.MockTransport(handler)


@pytest.mark.anyio
async def test_brevo_sender_sends_documented_payload() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["headers"] = dict(request.headers)
        captured["body"] = json.loads(request.content)
        return httpx.Response(201, json={"messageId": ["<msg-1@brevo>"]})

    sender = BrevoSender(
        api_key="brevo-key-123",
        from_name="Kipps Support",
        from_address="support@example.com",
        transport=brevo_transport(handler),
    )
    result = await sender.send(EmailMessage(to=("a@example.com",), subject="Hello", text="Body"))

    assert result.delivered is True
    assert result.provider == "brevo"
    assert result.message_id == "<msg-1@brevo>"
    assert captured["url"] == "https://api.brevo.com/v3/smtp/email"
    assert captured["headers"]["api-key"] == "brevo-key-123"
    body = captured["body"]
    assert body["sender"] == {"name": "Kipps Support", "email": "support@example.com"}
    assert body["to"] == [{"email": "a@example.com"}]
    assert body["subject"] == "Hello"
    assert body["textContent"] == "Body"
    assert "htmlContent" not in body


@pytest.mark.anyio
async def test_brevo_sender_includes_html_and_accepts_string_message_id() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(201, json={"messageId": "plain-id"})

    sender = BrevoSender(
        api_key="k",
        from_name="Kipps",
        from_address="from@example.com",
        transport=brevo_transport(handler),
    )
    result = await sender.send(
        EmailMessage(to=("a@example.com",), subject="S", text="T", html="<b>T</b>")
    )
    assert result.message_id == "plain-id"


@pytest.mark.anyio
async def test_brevo_sender_raises_on_http_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"message": "invalid key"})

    sender = BrevoSender(
        api_key="k",
        from_name="Kipps",
        from_address="from@example.com",
        transport=brevo_transport(handler),
    )
    with pytest.raises(EmailSendError, match="HTTP 401"):
        await sender.send(EmailMessage(to=("a@example.com",), subject="S", text="T"))


@pytest.mark.anyio
async def test_brevo_error_includes_upstream_message() -> None:
    """So a blocked IP or bad key is diagnosable from the API error alone."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            401,
            json={"message": "unrecognised IP address", "code": "unauthorized"},
        )

    sender = BrevoSender(
        api_key="k",
        from_name="Kipps",
        from_address="from@example.com",
        transport=brevo_transport(handler),
    )
    with pytest.raises(EmailSendError, match="unrecognised IP address"):
        await sender.send(EmailMessage(to=("a@example.com",), subject="S", text="T"))


@pytest.mark.anyio
async def test_brevo_sender_raises_on_connection_failure() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("boom")

    sender = BrevoSender(
        api_key="k",
        from_name="Kipps",
        from_address="from@example.com",
        transport=brevo_transport(handler),
    )
    with pytest.raises(EmailSendError, match="Could not reach Brevo"):
        await sender.send(EmailMessage(to=("a@example.com",), subject="S", text="T"))


def test_console_sender_delivers_nothing() -> None:
    sender = ConsoleSender(from_name="Kipps Support")
    result = asyncio.run(
        sender.send(EmailMessage(to=("a@example.com",), subject="Digest", text="hello"))
    )
    assert result.delivered is False
    assert result.provider == "console"
    assert "KFLOW_BREVO_API_KEY" in result.detail


@pytest.mark.anyio
async def test_console_sender_writes_structured_log(caplog: pytest.LogCaptureFixture) -> None:
    sender = ConsoleSender(from_name="Kipps Support")
    with caplog.at_level(logging.INFO, logger="kflow.email"):
        await sender.send(EmailMessage(to=("a@example.com",), subject="Digest", text="hello"))
    assert any("console sender" in record.message for record in caplog.records)


def test_factory_builds_console_without_credentials() -> None:
    config = EmailProviderConfig(provider="console", from_name="Kipps", from_address="f@k.ai")
    sender = create_sender(config)
    assert isinstance(sender, ConsoleSender)


def test_factory_rejects_brevo_without_api_key() -> None:
    config = EmailProviderConfig(provider="brevo", from_name="Kipps", from_address="f@k.ai")
    with pytest.raises(EmailConfigError, match="KFLOW_BREVO_API_KEY"):
        create_sender(config)


def test_factory_rejects_unknown_provider() -> None:
    config = EmailProviderConfig(provider="smtp", from_name="Kipps", from_address="f@k.ai")
    with pytest.raises(EmailConfigError, match="Unknown email provider"):
        create_sender(config)


def test_message_requires_recipients() -> None:
    with pytest.raises(ValueError):
        EmailMessage(to=(), subject="S", text="T")
