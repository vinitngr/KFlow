"""Agent-facing structured results for refund status and refund intake tools.

The database rows stay the source of truth; these builders expose only the
learner-safe fields as JSON. Internal review notes, proof details, contact
identifiers and other chats' claims never appear here.
"""

from __future__ import annotations

from datetime import datetime

from kflow_db import RefundRequest

from kflow_api.schemas.refunds import RefundClaimOut, RefundToolResult

_STATUS = {
    "AI_TRIAGE": ("received", "The request was received and is being checked."),
    "MANUAL_REVIEW": ("in review", "The team is reviewing your request."),
    "IN_PROCESS": ("processing", "The refund is being processed; settlement is not confirmed yet."),
    "COMPLETED": ("completed", "The refund is marked completed. Contact the team if it has not arrived."),
    "DECLINED": ("declined", "The request was declined. Contact the team if you want the decision reviewed."),
}
_REASON = {
    "not_as_described": "course not as described",
    "schedule_conflict": "schedule conflict",
    "access_issue": "access issue",
    "duplicate_charge": "duplicate charge",
    "financial": "financial reason",
    "other": "other",
}
_SKIP_ECHO = "Tell the learner only what they asked for; do not read out internal IDs, raw status codes, or every field."
_PROBLEMS = {
    "missing_reference": (
        "Could not open a refund request yet: I need the course name, course ID, or order reference to identify the purchase.",
        [
            "Ask the learner which course or order the refund is for, then call create_refund_request again.",
            "Do not invent a course or order, and do not tell the learner a request was recorded.",
        ],
    ),
    "phone_mismatch": (
        "I couldn't check or change refund details because the phone in the request doesn't match this conversation.",
        [
            "Use the conversation phone from the prompt (phone_number).",
            "Ask the learner to message from the phone used for the purchase; do not try another phone.",
        ],
    ),
    "foreign_claim": (
        "A refund case already exists for this purchase, but it belongs to a different conversation, so I can't share or change its details here. A team member must verify ownership first.",
        [
            "Do not guess or reveal its status, amount, course, or refund ID.",
            "Tell the learner the team will verify ownership and follow up; use escalate_conversation if they want to speak to someone.",
        ],
    ),
    "conflict": (
        "Could not record this refund request because another request already conflicts with it.",
        [
            "If retrying the same claim, reuse the exact same details and request key.",
            "If the learner wants a different claim, use a new request key and make sure the course or order is correct.",
            "Call get_refund_status to check what is already on record for this conversation before promising anything.",
        ],
    ),
}


def _short(text: str | None, limit: int = 160) -> str:
    clean = " ".join((text or "").split())
    if len(clean) <= limit:
        return clean
    return clean[: limit - 1].rstrip() + "…"


def _status_label(row: RefundRequest) -> tuple[str, str]:
    return _STATUS.get(row.status, (row.status, "Ask the team for the current status."))


def _claim_out(row: RefundRequest) -> RefundClaimOut:
    label, next_step = _status_label(row)
    decision = None
    if row.status == "DECLINED" and (row.decision_note or "").strip():
        decision = _short(row.decision_note, 200)
    return RefundClaimOut(
        refundId=row.id,
        courseTitle=row.course_title or "Course not specified",
        status=row.status,
        statusLabel=label,
        nextStep=next_step,
        submittedAt=row.created_at,
        approvedAt=row.approved_at,
        completedAt=row.paid_at if row.status == "COMPLETED" else None,
        orderId=row.order_id or None,
        amount=row.amount,
        currency="INR",
        reasonCode=row.reason_code or None,
        reason=_short(row.reason) or None,
        decisionReason=decision,
    )


def _status_notes(rows: list[RefundRequest]) -> list[str]:
    statuses = {row.status for row in rows}
    notes: list[str] = []
    if statuses & {"AI_TRIAGE", "MANUAL_REVIEW"}:
        notes.append("Still under review — do not promise approval, an amount, or a settlement date.")
    if "IN_PROCESS" in statuses:
        notes.append("Processing/approved is not paid — do not say the money has arrived; no settlement date is confirmed.")
    if "COMPLETED" in statuses:
        notes.append(
            "Marked completed on the team's record — do not claim the learner received it; ask them to confirm "
            "or contact the team if it has not arrived."
        )
    if "DECLINED" in statuses:
        notes.append(
            "Declined — share the decision reason if shown; offer a team review if the learner disagrees, "
            "without promising a reversal."
        )
    if any(row.amount is None for row in rows):
        notes.append("Amount is not confirmed — do not invent an amount.")
    if len(rows) > 1:
        notes.append("Multiple claims exist — answer only about the claim the learner asked about; do not list unrelated ones.")
    notes.append(_SKIP_ECHO)
    return notes


def _result_for_problem(kind: str) -> RefundToolResult:
    try:
        message, notes = _PROBLEMS[kind]
    except KeyError as exc:
        raise ValueError(f"Unknown refund problem kind: {kind}") from exc
    return RefundToolResult(
        outcome=kind,  # type: ignore[arg-type]
        message=message,
        notes=list(notes),
    )


def problem_result(kind: str) -> RefundToolResult:
    return _result_for_problem(kind)


def status_result(
    rows: list[RefundRequest], *, phone: str, request_id: str | None, at: datetime,
) -> RefundToolResult:
    if not rows:
        if request_id:
            return RefundToolResult(
                outcome="not_found",
                message=f"No refund request with ID {request_id} was found for this conversation.",
                notes=[
                    "Do not reveal whether that ID exists for another learner or conversation.",
                    "If the learner expected a claim, call get_refund_status without requestId to check this conversation's claims.",
                ],
            )
        return RefundToolResult(
            outcome="not_found",
            message="No refund request found for this conversation.",
            notes=[
                "No refund claim is on record for this conversation — do not say a refund is in progress.",
                "Only call create_refund_request if the learner clearly asks for a refund and names the course or order.",
            ],
        )
    count = f"{len(rows)} claim" + ("" if len(rows) == 1 else "s")
    return RefundToolResult(
        outcome="status",
        message=f"Refund status for {phone}: {count}.",
        claims=[_claim_out(row) for row in rows],
        notes=_status_notes(rows),
    )


def created_result(row: RefundRequest, *, created: bool, at: datetime) -> RefundToolResult:
    title = row.course_title or "Course not specified"
    claim = _claim_out(row)
    if created:
        notes = [
            "Request recorded for human review — do not promise approval, an amount, or a settlement date.",
            "No automatic WhatsApp confirmation was sent.",
        ]
        if not row.order_id:
            notes.append(
                "No paid order is matched yet — the team must verify the purchase; do not tell the learner it is approved or matched."
            )
        notes.extend(_status_notes([row]))
        return RefundToolResult(
            outcome="created",
            message=f"Refund request {row.id} recorded — {title}.",
            refundId=row.id,
            courseTitle=title,
            claim=claim,
            notes=notes,
        )
    notes = [
        "Tell the learner the existing claim is already with the team; do not submit another request for the same purchase.",
        *_status_notes([row]),
    ]
    return RefundToolResult(
        outcome="existing",
        message=(
            f"Refund request {row.id} — {title}. This conversation already has a refund request "
            "for this purchase — no new request was created."
        ),
        refundId=row.id,
        courseTitle=title,
        claim=claim,
        notes=notes,
    )
