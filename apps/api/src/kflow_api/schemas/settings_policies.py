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
    # These govern the request_demo tool. Per-course demo setup (enabled,
    # capacity, allowance, session, meet link) lives on the course itself.
    autoApprove: bool = False
    sendJoinLink: bool = True
    waitlistWhenFull: bool = True


class NotificationSettings(BaseModel):
    paymentReceived: bool = True
    paymentFailed: bool = True
    paymentLinkExpired: bool = True
    refundReceived: bool = True
    refundApproved: bool = True
    refundRejected: bool = True
    batchSwitchConfirmed: bool = False


class EscalationPolicySettings(BaseModel):
    notifyAssigneeEmail: bool = True


class ActivityLoggingSettings(BaseModel):
    logTeam: bool = True
    logCourses: bool = True
    logEnrollments: bool = True
    logPayments: bool = True
    logRefunds: bool = True
    logDemand: bool = True
    logTools: bool = True
    logOperations: bool = True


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
    "refundPolicy": [
        _spec("autoThreshold", "number", "Auto-check threshold", "Claims at or above this score are pre-verified and wait for one-click approval.", min=50, max=100, unit="%"),
        _spec("highValue", "number", "High-value gate", "Refunds above this amount, or with no proof, go to Needs review.", min=0, unit="₹"),
        _spec("windowDays", "number", "Refund window", "Advisory days from payment; later claims need a documented policy exception.", min=1, max=90, unit="days"),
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
        _spec("autoApprove", "boolean", "Auto-approve demo requests", "Approve a demo request automatically when a seat is available."),
        _spec("sendJoinLink", "boolean", "Send join link on approval", "Include the course demo meeting link when a demo is approved."),
        _spec("waitlistWhenFull", "boolean", "Waitlist when full", "Put new demo requests on the waitlist when the course demo capacity is reached."),
    ],
    "notifications": [
        _spec("paymentReceived", "boolean", "Payment received", "Confirm a completed payment."),
        _spec("paymentFailed", "boolean", "Payment failed", "Help the learner retry a failed payment."),
        _spec("paymentLinkExpired", "boolean", "New payment link", "Share a replacement when an old payment link expires."),
        _spec("refundReceived", "boolean", "Refund request received", "Acknowledge a new refund request."),
        _spec("refundApproved", "boolean", "Refund approved", "Tell the learner when a refund is approved."),
        _spec("refundRejected", "boolean", "Refund declined", "Share the reason when a refund is declined."),
        _spec("batchSwitchConfirmed", "boolean", "Batch switch confirmed", "Confirm a learner's new batch."),
    ],
    "escalation": [
        _spec("notifyAssigneeEmail", "boolean", "Notify assignee by email", "Email the assigned teammate with the learner summary and chat link."),
    ],
    "activityLogging": [
        _spec("logTeam", "boolean", "Team changes", "Member invites and profile updates."),
        _spec("logCourses", "boolean", "Course changes", "Courses, batches, and demo requests."),
        _spec("logEnrollments", "boolean", "Enrollments", "Enrollment and batch assignment events."),
        _spec("logPayments", "boolean", "Payments", "Orders and payment events."),
        _spec("logRefunds", "boolean", "Refunds", "Refund requests and decisions."),
        _spec("logDemand", "boolean", "Demand", "Unmet course demand changes."),
        _spec("logTools", "boolean", "Tool issues", "Failures from Kipps tool calls."),
        _spec("logOperations", "boolean", "Operations", "Demand and escalation events."),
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
