"""Provider-neutral payment webhook receiver.

The route stays deliberately thin: it reads the raw body (the signature is
verified over raw bytes, never re-serialized JSON) and delegates. Every
provider-specific detail lives in the gateway adapter under `packages/payments`.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from kflow_api.config import Settings
from kflow_api.plugins.dependencies import get_db, get_payment_gateway, get_settings
from kflow_api.schemas.payments import WebhookAckResponse
from kflow_api.services.payments import apply_payment_webhook

router = APIRouter(tags=["payments"])


@router.post(
    "/webhook",
    response_model=WebhookAckResponse,
    summary="Payment gateway webhook (Razorpay payment link events)",
    description=(
        "Verifies the provider signature over the raw body, dedupes by provider "
        "event id, and applies the normalized outcome to the order."
    ),
)
async def payment_webhook(
    request: Request,
    gateway=Depends(get_payment_gateway),
    db: Session = Depends(get_db),
    config: Settings = Depends(get_settings),
) -> WebhookAckResponse:
    raw = await request.body()
    result = apply_payment_webhook(db, gateway, config, raw, dict(request.headers))
    return WebhookAckResponse(**result)
