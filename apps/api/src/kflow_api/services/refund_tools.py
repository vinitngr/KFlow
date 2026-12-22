"""Agent-facing refund tools: readable text and expected outcomes as results.

Expected business outcomes (no matching record, repeat claim, phone mismatch,
missing reference, conflicting key) return `{ok: true, result: "..."}` so the
Kipps agent can explain them instead of treating them as a failed tool call.
Only unexpected server errors stay HTTP errors.
"""

from sqlalchemy import select
from kflow_core.phone import normalize_phone
from kflow_db import RefundRequest, utcnow

from kflow_api.plugins.errors import ApiError
from kflow_api.schemas.refunds import RefundToolResult
from kflow_api.services.refund_intake import intake_refund
from kflow_api.services.refund_tool_text import (
    render_refund_created,
    render_refund_problem,
    render_refund_status,
)

_EXPECTED_ERRORS = {400, 403, 409, 422}


def _phone_mismatch(conversation_phone: str | None, payload_phone: str) -> bool:
    return bool(conversation_phone) and (
        normalize_phone(conversation_phone) != normalize_phone(payload_phone)
    )


def _problem_kind(exc: ApiError) -> str:
    message = exc.message.casefold()
    if "phone does not match" in message:
        return "phone_mismatch"
    if "provide the course name" in message:
        return "missing_reference"
    return "conflict"


def create_tool_refund(db, config, payload, conversation_phone):
    if _phone_mismatch(conversation_phone, payload.phone):
        return RefundToolResult(result=render_refund_problem("phone_mismatch"))
    if not (payload.orderId or payload.courseId or payload.courseTitle):
        return RefundToolResult(result=render_refund_problem("missing_reference"))
    try:
        outcome = intake_refund(db, config, payload, conversation_phone=conversation_phone)
    except ApiError as exc:
        if exc.status_code in _EXPECTED_ERRORS:
            return RefundToolResult(result=render_refund_problem(_problem_kind(exc)))
        raise
    conversation = normalize_phone(conversation_phone or payload.phone)
    row = outcome.row
    if row.conversation_phone != conversation:
        # The purchase already has a claim opened from another conversation.
        # Never leak its status/amount/ID into this chat.
        return RefundToolResult(result=render_refund_problem("foreign_claim"))
    return RefundToolResult(
        result=render_refund_created(row, created=outcome.created, at=utcnow())
    )


def tool_refund_status(db, payload, conversation_phone):
    if _phone_mismatch(conversation_phone, payload.phone):
        return RefundToolResult(result=render_refund_problem("phone_mismatch"))
    phone = normalize_phone(conversation_phone or payload.phone)
    query = select(RefundRequest).where(RefundRequest.conversation_phone == phone)
    if payload.requestId:
        query = query.where(RefundRequest.id == payload.requestId)
    rows = list(
        db.scalars(
            query.order_by(RefundRequest.created_at.desc(), RefundRequest.id.desc()).limit(20)
        )
    )
    # Never return order/contact evidence, reviewer notes, or another phone's
    # purchase details to an agent whose identity is only prompt-supplied.
    return RefundToolResult(
        result=render_refund_status(
            rows, phone=phone, request_id=payload.requestId, at=utcnow()
        )
    )
