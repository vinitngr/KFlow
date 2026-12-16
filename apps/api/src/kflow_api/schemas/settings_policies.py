"""Workspace-configurable policy sections stored in `workspace_settings.extra`.

These shapes are shared by PATCH input and GET output so the dashboard and API
always agree on defaults and bounds. Field metadata (`FIELD_SPECS`) travels to
the dashboard with the settings document so new options render without a UI
change; add a field to the model, add its spec, and the admin panel adapts.
"""

from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, Field

_TIME_RE = r"^([01]\d|2[0-3]):[0-5]\d$"
FieldKind = Literal["boolean", "number", "time", "select", "text"]


class EnrollmentPolicySettings(BaseModel):
    enforceBatchCapacity: bool = True
    requireLiveCourse: bool = True
    requireBatch: bool = True
    requireEmail: bool = False
    allowUnpaidSeatHold: bool = True
    # Learners may attend live sessions while payment is pending unless an
    # admin manually removes them.
    allowClassAccessWithoutPayment: bool = True
    oneActiveEnrollmentPerCourse: bool = True
    allowReenrollAfterDrop: bool = True
    autoAssignDefaultBatch: bool = False


class PaymentGatewaySettings(BaseModel):
    """Org-owned payment gateway credentials.

    These live in the workspace settings row (DB), not env: the gateway account
    belongs to the organisation, and `workspace_settings` is already keyed by
    org so a future multi-org version inherits per-org payment accounts.
    Secrets are write-only — GET responses carry `configured` flags instead.
    """

    provider: Literal["none", "razorpay"] = "none"
    razorpayKeyId: str = Field("", max_length=120)
    razorpayKeySecret: str = Field("", max_length=200)
    razorpayWebhookSecret: str = Field("", max_length=200)


class PaymentPolicySettings(BaseModel):
    currency: Literal["INR"] = "INR"
    paymentLinkExpiryMinutes: int = Field(1440, ge=5, le=43200)
    paymentGraceDays: int = Field(7, ge=0, le=90)
    allowLinkRegeneration: bool = True
    # 0 means unlimited link regenerations for a pending order.
    maxLinkRegenerations: int = Field(5, ge=0, le=100)
    autoDropUnpaidAfterGrace: bool = False
    allowManualMarkPaid: bool = True
    allowPartialPayments: bool = False
    expireUnpaidOrdersAfterDays: int = Field(30, ge=1, le=365)


class DemoPolicySettings(BaseModel):
    enabledByDefault: bool = True
    defaultMaxPerLearner: int = Field(1, ge=0, le=100)
    defaultCapacity: int = Field(25, ge=0, le=10000)
    defaultDurationMinutes: int = Field(45, ge=5, le=300)
    autoApprove: bool = False
    sendJoinLink: bool = True
    waitlistWhenFull: bool = True


class NotificationSettings(BaseModel):
    enrollmentConfirmed: bool = True
    paymentLinkCreated: bool = True
    paymentReceived: bool = True
    paymentReminder: bool = True
    paymentOverdue: bool = True
    demoApproved: bool = True
    demoWaitlisted: bool = True
    demoRejected: bool = True
    classStartingSoon: bool = True
    classStartingMinutes: int = Field(60, ge=5, le=1440)
    refundStatusUpdated: bool = True
    coursePublished: bool = True
    waitlistJoined: bool = True
    quietHoursEnabled: bool = False
    quietHoursStart: str = Field("21:00", pattern=_TIME_RE)
    quietHoursEnd: str = Field("09:00", pattern=_TIME_RE)


class SettingFieldSpec(BaseModel):
    key: str
    kind: FieldKind
    label: str
    description: str = ""
    min: int | None = None
    max: int | None = None
    unit: str | None = None
    options: list[str] | None = None


def _spec(
    key: str,
    kind: FieldKind,
    label: str,
    description: str,
    **extra: Any,
) -> dict[str, Any]:
    return {"key": key, "kind": kind, "label": label, "description": description, **extra}


# Human labels + input hints for every policy field, in display order. Only the
# fields present in the stored section are returned, and unknown future keys
# get an inferred spec so the dashboard still renders them.
FIELD_SPECS: dict[str, list[dict[str, Any]]] = {
    "escalation": [
        _spec("reroute", "boolean", "Auto re-route on missed SLA", "If nobody grabs a chat in time, email the next best person."),
        _spec("welcome", "boolean", "Tell the customer when a person joins", "Sends a short WhatsApp message when someone grabs the chat."),
        _spec("leaveNotice", "boolean", "Tell the customer when a person leaves", "Sends a short WhatsApp message when the assigned team member steps away or unassigns."),
        _spec("waitingNotice", "boolean", "Tell the customer while waiting", "Reassures the customer that someone from the team will reply shortly."),
        _spec("maxReroutes", "number", "Max re-routes per chat", "How many times an unanswered chat may be handed to the next person (0 disables re-routing).", min=0, max=20, unit="routes"),
        _spec("autoReassignWhenOffline", "boolean", "Re-assign when an assignee is offline", "If the assigned person goes offline mid-chat, move it to the next best available teammate."),
        _spec("notifyAssigneeEmail", "boolean", "Email the new assignee", "Notify the teammate by email when a chat is assigned to them."),
        _spec("notifyAssigneeWhatsapp", "boolean", "WhatsApp the new assignee", "Notify the teammate on WhatsApp when a chat is assigned to them."),
    ],
    "refundPolicy": [
        _spec("autoThreshold", "number", "Auto-check threshold", "Claims at or above this score are pre-verified and wait for one-click approval.", min=50, max=100, unit="%"),
        _spec("highValue", "number", "High-value gate", "Refunds above this amount, or with no proof, go to Needs review.", min=0, unit="₹"),
        _spec("windowDays", "number", "Refund window", "Days from purchase inside which a refund can be raised.", min=1, max=90, unit="days"),
        _spec("progressLimit", "number", "Progress limit", "Learners past this course progress are not auto-approved.", min=0, max=100, unit="%"),
        _spec("processingDays", "number", "Processing time", "Expected number of days shown to learners until the refund settles.", min=1, max=60, unit="days"),
        _spec("allowPartialRefunds", "boolean", "Allow partial refunds", "Let admins refund part of the order instead of the full amount."),
        _spec("requireProof", "boolean", "Require payment proof", "Refunds without a proof are sent to Needs review."),
    ],
    "enrollmentPolicy": [
        _spec("requireLiveCourse", "boolean", "Require a Live course", "Draft or archived courses cannot take enrollments."),
        _spec("requireBatch", "boolean", "Require an open batch", "Learners must be assigned to a batch that is still enrolling."),
        _spec("enforceBatchCapacity", "boolean", "Enforce batch capacity", "Refuse new enrollments once the batch is full."),
        _spec("requireEmail", "boolean", "Require email at enrollment", "Ask for an email before creating the payment link."),
        _spec("allowUnpaidSeatHold", "boolean", "Hold a seat while payment is pending", "Reserve capacity when the payment link is created, before payment arrives."),
        _spec("allowClassAccessWithoutPayment", "boolean", "Allow class access before payment", "Learners can attend live sessions while payment is pending unless an admin manually removes them."),
        _spec("oneActiveEnrollmentPerCourse", "boolean", "One active enrollment per course", "Block a second active enrollment for the same learner and course."),
        _spec("allowReenrollAfterDrop", "boolean", "Allow re-enrollment after dropping", "A learner who dropped can enroll in the same course again."),
        _spec("autoAssignDefaultBatch", "boolean", "Auto-assign the default batch", "When no batch is specified, pick the first open batch automatically."),
    ],
    "paymentPolicy": [
        _spec("currency", "select", "Currency", "Currency used for course prices and payment links.", options=["INR"]),
        _spec("paymentLinkExpiryMinutes", "number", "Payment link expiry", "Minutes before an unused Razorpay payment link expires.", min=5, max=43200, unit="min"),
        _spec("paymentGraceDays", "number", "Payment grace period", "Days a learner keeps the seat after the link expires before follow-up.", min=0, max=90, unit="days"),
        _spec("allowLinkRegeneration", "boolean", "Allow link regeneration", "Admins and agents can create a fresh payment link for an unpaid order."),
        _spec("maxLinkRegenerations", "number", "Max link regenerations", "How many replacement links one pending order may get (0 = unlimited).", min=0, max=100, unit="links"),
        _spec("autoDropUnpaidAfterGrace", "boolean", "Drop seat after grace", "Automatically release the seat when the grace period ends unpaid."),
        _spec("allowManualMarkPaid", "boolean", "Allow manual mark paid", "Admins can mark an order paid after verifying an off-platform transfer."),
        _spec("allowPartialPayments", "boolean", "Allow partial payments", "Accept a payment smaller than the course price."),
        _spec("expireUnpaidOrdersAfterDays", "number", "Expire unpaid orders", "Days after which an unpaid order is closed automatically.", min=1, max=365, unit="days"),
    ],
    "demoPolicy": [
        _spec("enabledByDefault", "boolean", "Demo enabled by default", "New courses start with demo classes turned on."),
        _spec("defaultMaxPerLearner", "number", "Max demos per learner", "How many demo classes one prospect may attend (0 = no cap).", min=0, max=100, unit="demos"),
        _spec("defaultCapacity", "number", "Default demo capacity", "Seats per demo class for new courses (0 = no cap).", min=0, max=10000, unit="seats"),
        _spec("defaultDurationMinutes", "number", "Default demo duration", "Minutes a demo class runs for.", min=5, max=300, unit="min"),
        _spec("autoApprove", "boolean", "Auto-approve demo requests", "Approve joiners automatically when a seat is available."),
        _spec("sendJoinLink", "boolean", "Send join link on approval", "Share the meeting link automatically once a demo joiner is approved."),
        _spec("waitlistWhenFull", "boolean", "Waitlist when full", "Put new demo requests on the waitlist when capacity is reached."),
    ],
    "notifications": [
        _spec("enrollmentConfirmed", "boolean", "Enrollment confirmed", "Message the learner once their seat is confirmed."),
        _spec("paymentLinkCreated", "boolean", "Payment link created", "Send the payment link as soon as the order is created."),
        _spec("paymentReceived", "boolean", "Payment received", "Thank the learner and confirm payment when it arrives."),
        _spec("paymentReminder", "boolean", "Payment reminder", "Nudge the learner while the payment link is still unused."),
        _spec("paymentOverdue", "boolean", "Payment overdue", "Notify the learner when the grace period has passed."),
        _spec("demoApproved", "boolean", "Demo approved", "Tell the prospect their demo seat is confirmed."),
        _spec("demoWaitlisted", "boolean", "Demo waitlisted", "Tell the prospect they are on the demo waitlist."),
        _spec("demoRejected", "boolean", "Demo rejected", "Tell the prospect their demo request was declined."),
        _spec("classStartingSoon", "boolean", "Class starting soon", "Send a reminder before a live session begins."),
        _spec("classStartingMinutes", "number", "Reminder lead time", "Minutes before the class the reminder is sent.", min=5, max=1440, unit="min"),
        _spec("refundStatusUpdated", "boolean", "Refund status updated", "Tell the learner when their refund moves to a new stage."),
        _spec("coursePublished", "boolean", "Course published", "Notify interested learners when a course goes live."),
        _spec("waitlistJoined", "boolean", "Waitlist joined", "Confirm a learner joined a course waitlist."),
        _spec("quietHoursEnabled", "boolean", "Enable quiet hours", "Hold notifications until the quiet window ends."),
        _spec("quietHoursStart", "time", "Quiet hours start", "Local time when sending pauses, 24-hour format."),
        _spec("quietHoursEnd", "time", "Quiet hours end", "Local time when sending resumes."),
    ],
}


def _infer_spec(key: str, value: Any) -> SettingFieldSpec:
    label = re.sub(r"(?<!^)(?=[A-Z])", " ", key).strip().capitalize()
    if isinstance(value, bool):
        return SettingFieldSpec(key=key, kind="boolean", label=label)
    if isinstance(value, int | float):
        return SettingFieldSpec(key=key, kind="number", label=label)
    return SettingFieldSpec(key=key, kind="text", label=label)


def section_field_specs(section: str, values: dict[str, Any]) -> list[SettingFieldSpec]:
    """Ordered field metadata for one stored section (keyed by camelCase)."""
    specs: list[SettingFieldSpec] = []
    seen: set[str] = set()
    for raw in FIELD_SPECS.get(section, []):
        key = str(raw["key"])
        if key not in values:
            continue
        specs.append(SettingFieldSpec(**raw))
        seen.add(key)
    for key, value in values.items():
        if key not in seen:
            specs.append(_infer_spec(key, value))
    return specs
