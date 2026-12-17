"""Agent-facing enrollment/payment tool routes (Kipps → KFlow).

One file per tool, API-key guarded, phone-locked. Registering a tool also
means adding it to `docs/kipps/tools-api.md` and `docs/tools-catalog.md`.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from kflow_api.config import Settings
from kflow_api.plugins.dependencies import (
    get_db,
    get_payment_gateway,
    get_settings,
    require_tool_key,
    tool_phone_from_request,
)
from kflow_api.schemas.tool_payments import (
    ToolEnrollRequest,
    ToolEnrollResponse,
    ToolOrderRequest,
    ToolOrderStatusResponse,
)
from kflow_api.services import tool_payments

router = APIRouter()


@router.post(
    "/enroll_learner",
    response_model=ToolEnrollResponse,
    operation_id="tool_enroll_learner",
    summary="Enroll a learner and return the payment link",
    description=(
        "Creates or reuses the enrollment + pending order for this conversation's "
        "phone and returns a gateway payment link. The learner's email is required: "
        "the mentor admits them to Google Meet with it. Idempotent: re-running with "
        "the same idempotency key (or for the same learner) returns the same order."
    ),
)
def enroll_learner(
    payload: ToolEnrollRequest,
    phone: str | None = Depends(tool_phone_from_request),
    key=Depends(require_tool_key),
    db: Session = Depends(get_db),
    config: Settings = Depends(get_settings),
    gateway=Depends(get_payment_gateway),
) -> ToolEnrollResponse:
    return tool_payments.enroll_learner(db, config, gateway, payload, phone)


@router.post(
    "/create_order",
    response_model=ToolEnrollResponse,
    operation_id="tool_create_order",
    summary="Create a payment order for an enrolled learner",
    description=(
        "Creates (or reuses) the pending order + payment link for this phone and "
        "course. The learner must exist already — call enroll_learner first."
    ),
)
def create_order(
    payload: ToolOrderRequest,
    phone: str | None = Depends(tool_phone_from_request),
    key=Depends(require_tool_key),
    db: Session = Depends(get_db),
    config: Settings = Depends(get_settings),
    gateway=Depends(get_payment_gateway),
) -> ToolEnrollResponse:
    return tool_payments.create_order(db, config, gateway, payload, phone)


@router.post(
    "/check_payment_status",
    response_model=ToolOrderStatusResponse,
    operation_id="tool_check_payment_status",
    summary="Report gateway-webhook payment truth for this phone",
    description=(
        "Phone-locked: returns the order status for this conversation's phone and "
        "course (or orderId). Never confirms money by chat."
    ),
)
def check_payment_status(
    payload: ToolOrderRequest,
    phone: str | None = Depends(tool_phone_from_request),
    key=Depends(require_tool_key),
    db: Session = Depends(get_db),
    config: Settings = Depends(get_settings),
) -> ToolOrderStatusResponse:
    return tool_payments.payment_status(db, config, payload, phone)


@router.post(
    "/regenerate_payment_link",
    response_model=ToolEnrollResponse,
    operation_id="tool_regenerate_payment_link",
    summary="Create a fresh payment link for an unpaid order",
    description=(
        "Creates a replacement link for this phone's unpaid order, subject to the "
        "workspace payment policy (regeneration allowed + max count)."
    ),
)
def regenerate_payment_link(
    payload: ToolOrderRequest,
    phone: str | None = Depends(tool_phone_from_request),
    key=Depends(require_tool_key),
    db: Session = Depends(get_db),
    config: Settings = Depends(get_settings),
    gateway=Depends(get_payment_gateway),
) -> ToolEnrollResponse:
    return tool_payments.regenerate_link(db, config, gateway, payload, phone)
