"""Gateway selection from server configuration."""

from __future__ import annotations

from .models import PaymentConfigError, PaymentGateway
from .razorpay import RazorpayTestGateway
from .transport import HttpTransport


def create_gateway(
    provider: str,
    *,
    razorpay_key_id: str = "",
    razorpay_key_secret: str = "",
    razorpay_webhook_secret: str = "",
    transport: HttpTransport | None = None,
    webhook_tolerance_seconds: int = 86_400,
) -> PaymentGateway:
    name = (provider or "razorpay").strip().lower()
    if name == "razorpay":
        return RazorpayTestGateway(
            key_id=razorpay_key_id.strip(),
            key_secret=razorpay_key_secret.strip(),
            webhook_secret=razorpay_webhook_secret.strip(),
            transport=transport,
            webhook_tolerance_seconds=webhook_tolerance_seconds,
        )
    raise PaymentConfigError(f"Unknown payment provider {provider!r}")
