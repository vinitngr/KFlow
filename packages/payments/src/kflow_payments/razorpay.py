"""Razorpay Payment Links adapter (test mode only).

All Razorpay-specific HTTP, signatures, and payload parsing live in this
module. Callers pass provider-neutral requests and receive provider-neutral
outcomes.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
from datetime import datetime, timezone
from typing import Any, Mapping

from .models import (
    PaymentConfigError,
    PaymentFailed,
    PaymentIgnored,
    PaymentLink,
    PaymentLinkRequest,
    PaymentSucceeded,
    PaymentUpstreamError,
    WebhookEvent,
    WebhookOutcome,
    WebhookPayloadError,
    WebhookReplayError,
    WebhookVerificationError,
)
from .razorpay_schemas import (
    RazorpayCustomer,
    RazorpayErrorResponse,
    RazorpayNotify,
    RazorpayPaymentLinkRequest,
    RazorpayPaymentLinkResponse,
    RazorpayWebhookEvent,
)
from .transport import HttpTransport, HttpxTransport

DEFAULT_BASE_URL = "https://api.razorpay.com/v1"
SIGNATURE_HEADER = "x-razorpay-signature"
EVENT_ID_HEADER = "x-razorpay-event-id"
TEST_KEY_PREFIX = "rzp_test_"


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _headers_lower(headers: Mapping[str, str]) -> dict[str, str]:
    return {str(key).lower(): str(value) for key, value in headers.items()}


class RazorpayTestGateway:
    """Razorpay adapter restricted to test-mode API keys."""

    name = "razorpay"

    def __init__(
        self,
        *,
        key_id: str,
        key_secret: str,
        webhook_secret: str,
        transport: HttpTransport | None = None,
        base_url: str = DEFAULT_BASE_URL,
        timeout_seconds: float = 15.0,
        webhook_tolerance_seconds: int = 86_400,
    ) -> None:
        if not key_id or not key_secret or not webhook_secret:
            raise PaymentConfigError(
                "Razorpay test credentials are missing: set KFLOW_RAZORPAY_KEY_ID, "
                "KFLOW_RAZORPAY_KEY_SECRET and KFLOW_RAZORPAY_WEBHOOK_SECRET on the server"
            )
        if key_id.startswith("rzp_live_"):
            raise PaymentConfigError(
                "Razorpay live mode is disabled; use Razorpay test-mode keys (rzp_test_...)"
            )
        if not key_id.startswith(TEST_KEY_PREFIX):
            raise PaymentConfigError(
                "Razorpay test-mode key id must start with rzp_test_"
            )
        self._key_id = key_id
        self._key_secret = key_secret
        self._webhook_secret = webhook_secret
        self._transport = transport or HttpxTransport()
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout_seconds
        self._tolerance = webhook_tolerance_seconds

    def create_payment_link(self, request: PaymentLinkRequest) -> PaymentLink:
        payload = RazorpayPaymentLinkRequest(
            amount=request.amount_subunits,
            currency=request.currency,
            accept_partial=request.accept_partial,
            first_min_partial_amount=(
                min(request.amount_subunits, 100) if request.accept_partial else None
            ),
            expire_by=int(_as_utc(request.expires_at).timestamp()),
            reference_id=request.reference_id,
            description=request.description,
            customer=RazorpayCustomer(
                name=request.customer_name,
                contact=request.customer_phone,
                email=request.customer_email,
            ),
            notify=RazorpayNotify(sms=False, email=False),
            reminder_enable=False,
            notes={"order_id": request.order_id},
        )
        raw = payload.model_dump(exclude_none=True)
        response = self._transport.post(
            f"{self._base_url}/payment_links",
            json=raw,
            headers=self._auth_headers(),
            timeout=self._timeout,
        )
        if response.status_code < 200 or response.status_code >= 300:
            parsed_error = RazorpayErrorResponse.model_validate(response.body).error
            detail = (parsed_error.description if parsed_error else None) or "Payment link creation failed"
            raise PaymentUpstreamError(detail, status_code=response.status_code)
        try:
            link = RazorpayPaymentLinkResponse.model_validate(response.body)
        except Exception as exc:  # pydantic ValidationError without leaking body
            raise PaymentUpstreamError("Razorpay returned an unexpected payment link response") from exc
        expires_at = (
            datetime.fromtimestamp(link.expire_by, tz=timezone.utc)
            if link.expire_by
            else _as_utc(request.expires_at)
        )
        return PaymentLink(
            provider=self.name,
            provider_link_id=link.id,
            url=link.short_url,
            status=link.status,
            expires_at=expires_at,
            amount_subunits=link.amount,
            currency=link.currency,
        )

    def verify_webhook(
        self, raw_body: bytes, headers: Mapping[str, str]
    ) -> WebhookEvent:
        normalized = _headers_lower(headers)
        signature = normalized.get(SIGNATURE_HEADER, "").strip()
        event_id = normalized.get(EVENT_ID_HEADER, "").strip()
        if not signature:
            raise WebhookVerificationError("Missing Razorpay webhook signature")
        if not event_id:
            raise WebhookVerificationError("Missing Razorpay webhook event id")
        expected = hmac.new(
            self._webhook_secret.encode("utf-8"), raw_body, hashlib.sha256
        ).hexdigest()
        if not hmac.compare_digest(expected, signature):
            raise WebhookVerificationError("Invalid Razorpay webhook signature")

        try:
            decoded: Any = json.loads(raw_body.decode("utf-8"))
            event = RazorpayWebhookEvent.model_validate(decoded)
        except Exception as exc:
            raise WebhookPayloadError("Webhook body is not a valid Razorpay event") from exc

        occurred_at = datetime.fromtimestamp(event.created_at, tz=timezone.utc)
        now = datetime.now(timezone.utc)
        if abs((now - occurred_at).total_seconds()) > self._tolerance:
            raise WebhookReplayError("Webhook event is outside the accepted replay window")

        outcome = self._outcome_of(event)
        return WebhookEvent(
            provider=self.name,
            event_id=event_id,
            event_type=event.event,
            occurred_at=occurred_at,
            outcome=outcome,
            payload=event.model_dump(mode="json"),
        )

    def _auth_headers(self) -> dict[str, str]:
        token = base64.b64encode(
            f"{self._key_id}:{self._key_secret}".encode("utf-8")
        ).decode("ascii")
        return {
            "Authorization": f"Basic {token}",
            "Content-Type": "application/json",
        }

    @staticmethod
    def _outcome_of(event: RazorpayWebhookEvent) -> WebhookOutcome:
        link_entity = event.payload.payment_link.entity if event.payload.payment_link else None
        payment_entity = event.payload.payment.entity if event.payload.payment else None

        if event.event in {"payment_link.paid", "payment_link.partially_paid"}:
            if link_entity is None:
                return PaymentIgnored(reason="Missing payment_link entity")
            amount = None
            if payment_entity and payment_entity.amount is not None:
                amount = payment_entity.amount
            elif link_entity.amount_paid:
                amount = link_entity.amount_paid
            elif link_entity.amount is not None:
                amount = link_entity.amount
            return PaymentSucceeded(
                reference_id=link_entity.reference_id,
                provider_link_id=link_entity.id,
                provider_payment_id=payment_entity.id if payment_entity else None,
                amount_subunits=amount,
                currency=(
                    payment_entity.currency if payment_entity and payment_entity.currency else link_entity.currency
                ),
            )

        if event.event in {"payment_link.cancelled", "payment.failed"}:
            return PaymentFailed(
                reference_id=link_entity.reference_id if link_entity else None,
                provider_link_id=link_entity.id if link_entity else None,
                reason=(payment_entity.error_description if payment_entity else None),
            )

        if event.event == "payment_link.expired":
            return PaymentIgnored(reason="Payment link expired")

        return PaymentIgnored(reason=f"Unsupported event: {event.event}")
