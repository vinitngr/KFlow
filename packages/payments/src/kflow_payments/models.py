"""Provider-neutral payment gateway contract.

The rest of KFlow talks to this boundary: create a payment link, verify an
inbound webhook over its raw body, and receive a normalized outcome. Provider
wire shapes and credentials stay inside adapter modules.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal, Mapping, Protocol, runtime_checkable


class PaymentGatewayError(Exception):
    """Base error for the payments boundary."""


class PaymentConfigError(PaymentGatewayError):
    """Missing/invalid server credentials or a disabled gateway mode."""


class PaymentTransportError(PaymentGatewayError):
    """The provider could not be reached or returned an unexpected response."""


class PaymentTransportTimeout(PaymentTransportError):
    """The provider did not answer before the client timeout."""


class PaymentUpstreamError(PaymentGatewayError):
    """The provider rejected the request with an error response."""

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class WebhookVerificationError(PaymentGatewayError):
    """The inbound webhook signature or required auth headers are missing/invalid."""


class WebhookReplayError(PaymentGatewayError):
    """The inbound webhook is outside the accepted replay window."""


class WebhookPayloadError(PaymentGatewayError):
    """The verified webhook body is not a valid provider event."""


@dataclass(frozen=True)
class PaymentLinkRequest:
    """Create one hosted payment link. Amounts are integer currency subunits."""

    order_id: str
    reference_id: str
    amount_subunits: int
    currency: str
    description: str
    customer_name: str
    customer_phone: str
    customer_email: str | None
    expires_at: datetime
    accept_partial: bool = False
    provider_key: str | None = None


@dataclass(frozen=True)
class PaymentLink:
    provider: str
    provider_link_id: str
    url: str
    status: str
    expires_at: datetime | None
    amount_subunits: int
    currency: str


@dataclass(frozen=True)
class PaymentSucceeded:
    kind: Literal["paid"] = "paid"
    reference_id: str | None = None
    provider_link_id: str | None = None
    provider_payment_id: str | None = None
    amount_subunits: int | None = None
    currency: str | None = None


@dataclass(frozen=True)
class PaymentFailed:
    kind: Literal["failed"] = "failed"
    reference_id: str | None = None
    provider_link_id: str | None = None
    reason: str | None = None


@dataclass(frozen=True)
class PaymentIgnored:
    kind: Literal["ignored"] = "ignored"
    reason: str = ""


WebhookOutcome = PaymentSucceeded | PaymentFailed | PaymentIgnored


@dataclass(frozen=True)
class WebhookEvent:
    """Normalized event returned by a gateway after signature verification."""

    provider: str
    event_id: str
    event_type: str
    occurred_at: datetime
    outcome: WebhookOutcome
    payload: dict[str, Any] = field(default_factory=dict)


@runtime_checkable
class PaymentGateway(Protocol):
    name: str

    def create_payment_link(self, request: PaymentLinkRequest) -> PaymentLink: ...

    def verify_webhook(
        self, raw_body: bytes, headers: Mapping[str, str]
    ) -> WebhookEvent: ...
