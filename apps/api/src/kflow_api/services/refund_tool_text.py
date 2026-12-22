"""Agent-facing text for refund status and refund intake tools.

The database rows stay the source of truth; these renderers flatten the
learner-safe fields into a short brief. Internal review notes, proof details,
contact identifiers and other chats' claims never appear here.
"""

from __future__ import annotations

from datetime import datetime

from kflow_db import RefundRequest

_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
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


def _day(value: datetime) -> str:
    return f"{value.day} {_MONTHS[value.month - 1]} {value.year}"


def _stamp(value: datetime) -> str:
    return f"{_day(value)} {value:%H:%M} UTC"


def _money(amount: int) -> str:
    return f"₹{amount:,}"


def _short(text: str, limit: int = 160) -> str:
    clean = " ".join((text or "").split())
    if len(clean) <= limit:
        return clean
    return clean[: limit - 1].rstrip() + "…"


def _status_line(row: RefundRequest) -> tuple[str, str]:
    return _STATUS.get(row.status, (row.status, "Ask the team for the current status."))


def _reason_text(row: RefundRequest) -> str:
    label = _REASON.get(row.reason_code, row.reason_code or "other")
    reason = _short(row.reason)
    return f"{label} — {reason}" if reason else label


def _claim_details(row: RefundRequest) -> list[str]:
    label, next_step = _status_line(row)
    lines = [
        f"   status: {label} ({row.status})",
        f"   submitted: {_stamp(row.created_at)}",
    ]
    if row.status == "IN_PROCESS" and row.approved_at is not None:
        lines.append(f"   approved: {_day(row.approved_at)}")
    if row.status == "COMPLETED" and row.paid_at is not None:
        lines.append(f"   completed on record: {_day(row.paid_at)}")
    if row.order_id:
        lines.append(f"   order: {row.order_id}")
    else:
        lines.append("   order: not matched yet")
    if row.amount is not None:
        lines.append(f"   amount: {_money(row.amount)} (matched paid order)")
    else:
        lines.append("   amount: not confirmed yet")
    lines.append(f"   reason given: {_reason_text(row)}")
    if row.status == "DECLINED" and (row.decision_note or "").strip():
        lines.append(f"   decision reason: {_short(row.decision_note, 200)}")
    lines.append(f"   next step: {next_step}")
    return lines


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


def _finish(lines: list[str], notes: list[str]) -> str:
    while lines and not lines[-1]:
        lines.pop()
    lines.extend(["", "Notes for the agent:", *(f"- {note}" for note in notes)])
    return "\n".join(lines)


def render_refund_status(
    rows: list[RefundRequest], *, phone: str, request_id: str | None, at: datetime,
) -> str:
    stamp = _stamp(at)
    if not rows:
        if request_id:
            lines = [
                f"No refund request with ID {request_id} was found for this conversation.",
                f"As of {stamp}.",
            ]
            notes = [
                "Do not reveal whether that ID exists for another learner or conversation.",
                "If the learner expected a claim, call get_refund_status without requestId to check this conversation's claims.",
            ]
        else:
            lines = [f"No refund request found for this conversation ({phone}).", f"As of {stamp}."]
            notes = [
                "No refund claim is on record for this conversation — do not say a refund is in progress.",
                "Only call create_refund_request if the learner clearly asks for a refund and names the course or order.",
            ]
        return _finish(lines, notes)
    count = f"{len(rows)} claim" + ("" if len(rows) == 1 else "s")
    lines = [f"Refund status for {phone} | {count} | as of {stamp}", ""]
    for index, row in enumerate(rows, start=1):
        lines.append(f"{index}) {row.id} — {row.course_title or 'Course not specified'}")
        lines.extend(_claim_details(row))
        if index < len(rows):
            lines.append("")
    return _finish(lines, _status_notes(rows))


def render_refund_created(row: RefundRequest, *, created: bool, at: datetime) -> str:
    title = row.course_title or "Course not specified"
    if created:
        lines = [f"Refund request {row.id} recorded — {title}", f"As of {_stamp(at)}", ""]
        notes = [
            "Request recorded for human review — do not promise approval, an amount, or a settlement date.",
            "No automatic WhatsApp confirmation was sent.",
        ]
        if not row.order_id:
            notes.append(
                "No paid order is matched yet — the team must verify the purchase; do not tell the learner it is approved or matched."
            )
        notes.extend(_status_notes([row]))
    else:
        lines = [
            f"Refund request {row.id} — {title}",
            "This conversation already has a refund request for this purchase — no new request was created.",
            f"As of {_stamp(at)}",
            "",
        ]
        notes = [
            "Tell the learner the existing claim is already with the team; do not submit another request for the same purchase.",
            *_status_notes([row]),
        ]
    lines.extend(_claim_details(row))
    return _finish(lines, notes)


def render_refund_problem(kind: str) -> str:
    try:
        headline, notes = _PROBLEMS[kind]
    except KeyError as exc:
        raise ValueError(f"Unknown refund problem kind: {kind}") from exc
    return "\n".join([headline, "", "Notes for the agent:", *(f"- {note}" for note in notes)])
