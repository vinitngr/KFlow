from __future__ import annotations

from typing import Any, Mapping

import pytest
from kflow_kipps_client import (
    HttpResponse,
    KippsApiError,
    KippsClient,
    KippsConfig,
    KippsResponseError,
)
from pydantic import ValidationError

CONFIG = KippsConfig(base_url="https://backend.kipps.ai", api_key="test-key")

COMPONENTS = [
    {
        "type": "body",
        "parameters": [{"type": "text", "text": "Rohan"}],
    }
]


class FakeTransport:
    def __init__(self, *responses: HttpResponse | Exception) -> None:
        self.responses = list(responses)
        self.calls: list[dict[str, Any]] = []

    def request(
        self,
        method: str,
        url: str,
        *,
        params: Mapping[str, Any] | None = None,
        json: Any = None,
        headers: Mapping[str, str] | None = None,
        timeout: float,
    ) -> HttpResponse:
        self.calls.append(
            {
                "method": method,
                "url": url,
                "json": json,
                "headers": dict(headers or {}),
                "timeout": timeout,
            }
        )
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


def make_client(*responses: HttpResponse | Exception) -> tuple[KippsClient, FakeTransport]:
    transport = FakeTransport(*responses)
    client = KippsClient(CONFIG, transport=transport, sleep=lambda _: None)
    return client, transport


def test_send_template_external_posts_documented_fields() -> None:
    client, transport = make_client(
        HttpResponse(200, {"message": "queued", "message_id": "wamid-1"})
    )
    result = client.messages.send_template(
        agent_uuid="7d3c7f3a-9d2e-4f0a-8b1c-1234567890ab",
        to="+919876543210",
        template_name="refund_status_update",
        parameters="Rohan",
        conversation_id="0e6f6c6c-1c2d-4e3f-9a0b-abcdef123456",
        template_components='[{"type": "body"}]',
    )

    assert result.root == {"message": "queued", "message_id": "wamid-1"}
    call = transport.calls[0]
    assert call["method"] == "POST"
    assert call["url"] == (
        "https://backend.kipps.ai/integrations/external/whatsapp/send-template/"
    )
    assert call["headers"]["Authorization"] == "Api-Key test-key"
    assert call["headers"]["Content-Type"] == "application/json"
    assert call["json"] == {
        "agent_uuid": "7d3c7f3a-9d2e-4f0a-8b1c-1234567890ab",
        "to": "+919876543210",
        "template_name": "refund_status_update",
        "parameters": "Rohan",
        "conversation_id": "0e6f6c6c-1c2d-4e3f-9a0b-abcdef123456",
        "template_components": '[{"type": "body"}]',
    }


def test_send_template_agent_uses_explicit_whatsapp_number_and_omits_unset() -> None:
    client, transport = make_client(
        HttpResponse(200, {"message": "queued", "message_id": "wamid-2"})
    )
    result = client.messages.send_template(
        agent_uuid="7d3c7f3a-9d2e-4f0a-8b1c-1234567890ab",
        to="919876543210",
        template_name="refund_status_update",
        template_components=COMPONENTS,
        whatsapp_number="919800000000",
    )

    assert result.root["message_id"] == "wamid-2"
    call = transport.calls[0]
    assert call["url"] == (
        "https://backend.kipps.ai/integrations/whatsapp-agent/send-template/"
    )
    assert call["json"] == {
        "agent_uuid": "7d3c7f3a-9d2e-4f0a-8b1c-1234567890ab",
        "to": "919876543210",
        "template_name": "refund_status_update",
        "template_components": COMPONENTS,
        "whatsapp_number": "919800000000",
    }


def test_send_notification_fills_refund_template_body() -> None:
    client, transport = make_client(HttpResponse(200, {"message": "queued"}))

    client.messages.send_notification(
        agent_uuid="7d3c7f3a-9d2e-4f0a-8b1c-1234567890ab",
        whatsapp_number="919800000000", to="919876543210",
        event="refundApproved", values=("Rohan", "RFD-1", "Python", "₹1,499"),
    )

    payload = transport.calls[0]["json"]
    assert payload["template_name"] == "refund_approved"
    assert payload["template_components"] == [{"type": "body", "parameters": [
        {"type": "text", "text": value} for value in ("Rohan", "RFD-1", "Python", "₹1,499")
    ]}]


def test_send_template_validates_required_fields_before_request() -> None:
    client, transport = make_client()

    with pytest.raises(ValidationError):
        client.messages.send_template(
            agent_uuid="",
            to="919876543210",
            template_name="refund_status_update",
        )
    assert transport.calls == []


def test_send_template_rejects_unexpected_response_shape() -> None:
    client, _ = make_client(HttpResponse(200, ["not", "an", "object"]))

    with pytest.raises(KippsResponseError):
        client.messages.send_template(
            agent_uuid="7d3c7f3a-9d2e-4f0a-8b1c-1234567890ab",
            to="919876543210",
            template_name="refund_status_update",
        )


def test_send_template_surfaces_kipps_api_error() -> None:
    client, transport = make_client(
        HttpResponse(400, {"detail": "template not found"})
    )

    with pytest.raises(KippsApiError) as caught:
        client.messages.send_template(
            agent_uuid="7d3c7f3a-9d2e-4f0a-8b1c-1234567890ab",
            to="919876543210",
            template_name="missing_template",
        )

    assert caught.value.status_code == 400
    assert caught.value.message == "template not found"
    assert len(transport.calls) == 1
