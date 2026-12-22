"""Render `get_learner_context` records as compact text for the Kipps agent.

The structured models stay the contract (`format="json"` for callers that need
them); this module only flattens them so the agent reads a short brief instead
of a nested payload. Internal ids the agent never speaks (enrollment id, batch
id, demo registration id) are dropped; ids it chains into another tool
(courseId, orderId, refundId) are kept.
"""

from __future__ import annotations

from datetime import datetime

from kflow_api.schemas.tool_learner_context import (
    LearnerCourseMatch,
    LearnerDemo,
    LearnerEnrollment,
    LearnerPayment,
    LearnerRefund,
    ToolLearnerContextResponse,
)

_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
_ACTIVE_ENROLLMENT = {"active", "stalled"}
_REFUND_REVIEW = {"AI_TRIAGE", "MANUAL_REVIEW", "IN_PROCESS"}
_REFUND_LABEL = {
    "AI_TRIAGE": "received",
    "MANUAL_REVIEW": "in review",
    "IN_PROCESS": "processing",
    "COMPLETED": "completed",
    "DECLINED": "declined",
}
_MAX_NOTES = 8


def _day(value: datetime) -> str:
    return f"{value.day} {_MONTHS[value.month - 1]} {value.year}"


def _stamp(value: datetime) -> str:
    return f"{_day(value)} {value:%H:%M} UTC"


def _money(amount: int | None, currency: str | None) -> str:
    if amount is None:
        return "amount unknown"
    if (currency or "INR").upper() == "INR":
        return f"₹{amount:,}"
    return f"{amount:,} {currency}"


def _enrollment_line(row: LearnerEnrollment) -> str:
    parts = [row.status]
    if row.batchName and row.batchId:
        parts.append(f"batch {row.batchName} ({row.batchId})")
    elif row.batchName:
        parts.append(f"batch {row.batchName}")
    elif row.batchId:
        parts.append(f"batch {row.batchId}")
    if row.schedule:
        parts.append(row.schedule)
    if row.progress is not None:
        parts.append(f"progress {row.progress}%")
    return "enrollment: " + " | ".join(parts)


def _demo_line(row: LearnerDemo) -> str:
    parts = [row.status]
    if row.preferredBatchName:
        parts.append(f"prefers batch {row.preferredBatchName}")
    if row.nextSession is not None:
        parts.append(f"next session {_day(row.nextSession)}")
    parts.append(f"attended {row.attendanceCount}x")
    if row.allowanceRemaining is not None:
        parts.append(f"{row.allowanceRemaining} demo(s) left")
    return "demo: " + " | ".join(parts)


def _payment_line(row: LearnerPayment) -> str:
    text = f"payment: {row.status} {_money(row.amount, row.currency)}"
    if row.paidAt is not None:
        text += f" on {_day(row.paidAt)}"
    return f"{text} ({row.orderId})"


def _refund_line(row: LearnerRefund) -> str:
    label = _REFUND_LABEL.get(row.status, row.status)
    return (
        f"refund: {label} {_money(row.amount, row.currency)}"
        f" raised {_day(row.submittedAt)} ({row.refundId})"
    )


def _detail_lines(match: LearnerCourseMatch) -> list[str]:
    lines: list[str] = []
    for row in match.enrollments or []:
        lines.append(f"   {_enrollment_line(row)}")
    if match.hasMoreEnrollments:
        lines.append("   (older enrollments not shown)")
    for row in match.demos or []:
        lines.append(f"   {_demo_line(row)}")
    if match.hasMoreDemos:
        lines.append("   (older demos not shown)")
    for row in match.payments or []:
        lines.append(f"   {_payment_line(row)}")
    if match.hasMorePayments:
        lines.append("   (older payments not shown)")
    for row in match.refunds or []:
        lines.append(f"   {_refund_line(row)}")
        lines.append(f"      next step: {row.nextStep}")
    if match.hasMoreRefunds:
        lines.append("   (older refunds not shown)")
    return lines


def agent_notes(
    course_title: str,
    enrollments: list[LearnerEnrollment],
    demos: list[LearnerDemo],
    payments: list[LearnerPayment],
    refunds: list[LearnerRefund],
) -> list[str]:
    """Guardrails derived from the records so the agent does not misread them.

    Computed from the full per-course rows before `section` filtering, so the
    default `summary` section still carries them.
    """
    notes: list[str] = []
    statuses = {row.status for row in enrollments}
    if statuses & _ACTIVE_ENROLLMENT:
        notes.append(f"Already enrolled in {course_title} — do not sell it again.")
    if "completed" in statuses:
        notes.append(f"Completed {course_title} — do not sell it again.")
    if "dropped" in statuses:
        notes.append(f"{course_title} was dropped — mention it only if the learner asks.")

    refund_states = {row.status for row in refunds}
    if refund_states & _REFUND_REVIEW:
        notes.append(
            f"Refund for {course_title} is under review — do not promise approval, an amount, or a date."
        )
    if "COMPLETED" in refund_states:
        notes.append(
            f"Refund for {course_title} is marked completed — settlement is not confirmed until the learner says it arrived."
        )
    if "DECLINED" in refund_states:
        notes.append(
            f"Refund for {course_title} was declined — offer to connect the learner with the team for a review."
        )

    paid = any(row.status == "paid" for row in payments)
    pending = any(row.status == "pending" for row in payments)
    if paid and not statuses:
        notes.append(f"Paid for {course_title} with no enrollment on record — flag it to the team.")
    if pending and not paid:
        notes.append(
            f"Payment for {course_title} is still pending — the payment link is not a completed payment."
        )
    if demos and not statuses:
        notes.append(f"Demo for {course_title} is not an enrollment — do not treat it as one.")
    return notes


def render_learner_context(
    response: ToolLearnerContextResponse,
    *,
    phone: str,
    notes: list[str],
) -> str:
    stamp = _stamp(response.asOf)
    matches = response.matches or []
    if not matches:
        lines = [
            f"No stored course, demo, payment, or refund records for this conversation ({phone}).",
            f"As of {stamp}.",
        ]
    else:
        count = f"{len(matches)} course" + ("" if len(matches) == 1 else "s")
        lines = [f"Learner records for {phone} | {count} | as of {stamp}", ""]
        for index, match in enumerate(matches, start=1):
            lines.append(f"{index}) {match.courseTitle} ({match.courseId})")
            detail = _detail_lines(match)
            if detail:
                lines.extend(detail)
            else:
                lines.append(f"   status: {match.statusSummary or 'no records'}")
            lines.append("")
    lines.append("Notes for the agent:")
    for note in notes[:_MAX_NOTES]:
        lines.append(f"- {note}")
    return "\n".join(lines)
