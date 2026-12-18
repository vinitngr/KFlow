from sqlalchemy import select
from kflow_core.phone import normalize_phone
from kflow_db import RefundRequest
from kflow_api.plugins.errors import ApiError
from kflow_api.schemas.refunds import RefundToolResult
from kflow_api.services.refund_intake import create_refund


def create_tool_refund(db, config, payload, conversation_phone):
    row = create_refund(db, config, payload, conversation_phone=conversation_phone)
    if row.conversation_phone != normalize_phone(conversation_phone or payload.phone):
        return RefundToolResult(result="This purchase already has a refund case. A team member must verify ownership before sharing details.")
    return RefundToolResult(result=f"Refund {row.id}: {row.status}. Request received for human review. Do not promise approval, an amount, or a settlement date. Notifications have not been sent.")


def tool_refund_status(db, payload, conversation_phone):
    phone = normalize_phone(conversation_phone or payload.phone)
    if conversation_phone and phone != normalize_phone(payload.phone):
        raise ApiError(403, "FORBIDDEN", "Phone does not match conversation context")
    query = select(RefundRequest).where(RefundRequest.conversation_phone == phone)
    if payload.requestId:
        query = query.where(RefundRequest.id == payload.requestId)
    rows = list(db.scalars(query.order_by(RefundRequest.created_at.desc()).limit(20)))
    # Never return order/contact evidence, reviewer notes, or another phone's
    # purchase details to an agent whose identity is only prompt-supplied.
    lines = [f"{row.id}: {row.status}." for row in rows]
    return RefundToolResult(result="\n".join(lines) if lines else "No refund request found for this conversation.")
