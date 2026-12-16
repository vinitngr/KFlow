from __future__ import annotations

import hashlib
import hmac
import json
from datetime import datetime, timedelta, timezone
from typing import Any, Mapping

import pytest
from kflow_payments import (
    PaymentConfigError,
    PaymentLinkRequest,
    PaymentSucceeded,
    PaymentUpstreamError,
    RazorpayTestGateway,
    WebhookPayloadError,
    WebhookReplayError,
    WebhookVerificationError,
)
from kflow_payments.transport import HttpResponse

SECRET = "whsec_test_123"
KEY_ID = "rzp_test_abc"
KEY_SECRET = "secret_xyz"


class FakeTransport:
    def __init__(self, response: HttpResponse | Exception) -> None:
        self.response = response
        self.calls: list[dict[str, Any]] = []

    def post(
        self,
        url: str,
        *,
        json: dict[str, Any],
        headers: Mapping[str, str],
        timeout: float,
    ) -> HttpResponse:
        self.calls.append({"url": url, "json": json, "headers": dict(headers), "timeout": timeout})
        if isinstance(self.response, Exception):
            raise self.response
        return self.response


def _event(
    event: str = "payment_link.paid",
    *,
    event_id: str = "evt_1",
    created_at: int | None = None,
    signature: str | None = None,
) -> tuple[bytes, dict[str, str]]:
    body = {
        "entity": "event",
        "event": event,
        "contains": ["payment_link", "payment"],
        "payload": {
            "payment_link": {
                "entity": {
                    "id": "plink_1",
                    "reference_id": "ORD-1-L1",
                    "status": "paid",
                    "amount": 299900,
                    "amount_paid": 299900,
                    "currency": "INR",
                }
            },
            "payment": {
                "entity": {
                    "id": "pay_1",
                    "status": "captured",
                    "amount": 299900,
                    "currency": "INR",
                }
            },
        },
        "created_at": created_at
        if created_at is not None
        else int(datetime.now(timezone.utc).timestamp()),
    }
    raw = json.dumps(body, separators=(",", ":")).encode()
    sig = signature or hmac.new(SECRET.encode(), raw, hashlib.sha256).hexdigest()
    return raw, {
        "X-Razorpay-Signature": sig,
        "X-Razorpay-Event-Id": event_id,
    }


def _gateway(transport: FakeTransport | None = None) -> RazorpayTestGateway:
    return RazorpayTestGateway(
        key_id=KEY_ID,
        key_secret=KEY_SECRET,
        webhook_secret=SECRET,
        transport=transport,
    )


def test_rejects_live_keys_and_missing_config() -> None:
    with pytest.raises(PaymentConfigError, match="live mode is disabled"):
        RazorpayTestGateway(key_id="rzp_live_x", key_secret="s", webhook_secret="w")
    with pytest.raises(PaymentConfigError, match="test-mode key id"):
        RazorpayTestGateway(key_id="wrong", key_secret="s", webhook_secret="w")
    with pytest.raises(PaymentConfigError, match="missing"):
        RazorpayTestGateway(key_id=KEY_ID, key_secret="", webhook_secret="w")


def test_create_payment_link_builds_paise_request_and_parses_response() -> None:
    expires = datetime.now(timezone.utc) + timedelta(hours=1)
    transport = FakeTransport(
        HttpResponse(
            200,
            {
                "id": "plink_abc",
                "short_url": "https://rzp.io/i/abc",
                "status": "created",
                "amount": 299900,
                "currency": "INR",
                "expire_by": int(expires.timestamp()),
            },
        )
    )
    gateway = _gateway(transport)
    link = gateway.create_payment_link(
        PaymentLinkRequest(
            order_id="ORD-1",
            reference_id="ORD-1-L1",
            amount_subunits=299900,
            currency="INR",
            description="Course payment",
            customer_name="Asha Rao",
            customer_phone="+919999999999",
            customer_email="asha@example.com",
            expires_at=expires,
            accept_partial=True,
        )
    )
    assert link.provider_link_id == "plink_abc"
    assert link.url == "https://rzp.io/i/abc"
    assert link.amount_subunits == 299900
    assert len(transport.calls) == 1
    call = transport.calls[0]
    assert call["url"].endswith("/v1/payment_links")
    assert call["json"]["amount"] == 299900
    assert call["json"]["reference_id"] == "ORD-1-L1"
    assert call["json"]["accept_partial"] is True
    assert call["json"]["first_min_partial_amount"] == 100
    assert call["json"]["customer"] == {
        "name": "Asha Rao",
        "contact": "+919999999999",
        "email": "asha@example.com",
    }
    assert call["headers"]["Authorization"].startswith("Basic ")


def test_upstream_error_maps_without_leaking_credentials() -> None:
    transport = FakeTransport(
        HttpResponse(401, {"error": {"code": "BAD_REQUEST_ERROR", "description": "The api key provided is invalid"}})
    )
    with pytest.raises(PaymentUpstreamError, match="api key provided is invalid") as exc:
        _gateway(transport).create_payment_link(
            PaymentLinkRequest(
                order_id="ORD-1",
                reference_id="ORD-1-L1",
                amount_subunits=100,
                currency="INR",
                description="Course",
                customer_name="A",
                customer_phone="+919999999999",
                customer_email=None,
                expires_at=datetime.now(timezone.utc),
            )
        )
    assert exc.value.status_code == 401
    assert KEY_SECRET not in str(exc.value)


def test_webhook_verifies_hmac_and_normalizes_paid_event() -> None:
    raw, headers = _event()
    event = _gateway().verify_webhook(raw, headers)
    assert event.event_id == "evt_1"
    assert event.event_type == "payment_link.paid"
    assert isinstance(event.outcome, PaymentSucceeded)
    assert event.outcome.reference_id == "ORD-1-L1"
    assert event.outcome.provider_link_id == "plink_1"
    assert event.outcome.provider_payment_id == "pay_1"
    assert event.outcome.amount_subunits == 299900
    assert event.payload["event"] == "payment_link.paid"


def test_webhook_rejects_bad_signature_missing_event_id_and_stale_event() -> None:
    raw, headers = _event(signature="bad")
    with pytest.raises(WebhookVerificationError):
        _gateway().verify_webhook(raw, headers)

    raw, headers = _event()
    headers.pop("X-Razorpay-Event-Id")
    with pytest.raises(WebhookVerificationError):
        _gateway().verify_webhook(raw, headers)

    old = int((datetime.now(timezone.utc) - timedelta(days=3)).timestamp())
    raw, headers = _event(created_at=old)
    with pytest.raises(WebhookReplayError):
        _gateway().verify_webhook(raw, headers)


def test_webhook_rejects_invalid_payload() -> None:
    raw = b"not json"
    sig = hmac.new(SECRET.encode(), raw, hashlib.sha256).hexdigest()
    with pytest.raises(WebhookPayloadError):
        _gateway().verify_webhook(
            raw,
            {"x-razorpay-signature": sig, "x-razorpay-event-id": "evt_1"},
        )
