from __future__ import annotations

import copy

from sqlalchemy import select
from sqlalchemy.orm import Session

from kflow_email import available_providers
from kflow_db import DEFAULT_ORG_ID, TeamProfile, WorkspaceSettings, utcnow

from kflow_api.config import Settings
from kflow_api.plugins.errors import ApiError
from kflow_api.services.api_keys import list_api_keys
from kflow_api.schemas.admin import (
    AdminServerInfoOut,
    AdminSettingsOut,
    AdminSettingsResponse,
    EmailProviderFieldOut,
    EmailProviderOptionOut,
    EmailSettingsOut,
    PaymentGatewayOut,
    PolicyFieldSchemaOut,
    RefundPolicyOut,
    WorkspacePatchIn,
)
from kflow_api.schemas.settings_policies import (
    ActivityLoggingSettings,
    DemoPolicySettings,
    EscalationPolicySettings,
    EnrollmentPolicySettings,
    NotificationSettings,
    PaymentGatewaySettings,
    PaymentPolicySettings,
    section_field_specs,
)

# Wire-shaped defaults, seeded on first boot. Kept here (not in mock-data) so
# the API owns its own defaults and the dashboard stays UI-only.
DEFAULT_TAGS: list[str] = [
    "Refund",
    "Billing",
    "Sales",
    "Corporate",
    "Enrollment",
    "Course support",
    "Technical issue",
    "Certificate",
    "Feedback",
]

DEFAULT_REFUND_POLICY: dict[str, object] = {
    "autoThreshold": 85,
    "highValue": 10000,
    "windowDays": 7,
    "progressLimit": 20,
    "processingDays": 5,
    "allowPartialRefunds": False,
    "requireProof": True,
}
DEFAULT_ENROLLMENT_POLICY: dict[str, object] = EnrollmentPolicySettings().model_dump()
DEFAULT_PAYMENT_POLICY: dict[str, object] = PaymentPolicySettings().model_dump()
DEFAULT_PAYMENT_GATEWAY: dict[str, object] = PaymentGatewaySettings().model_dump()
DEFAULT_DEMO_POLICY: dict[str, object] = DemoPolicySettings().model_dump()
DEFAULT_NOTIFICATIONS: dict[str, object] = NotificationSettings().model_dump()
DEFAULT_ESCALATION: dict[str, object] = EscalationPolicySettings().model_dump()
DEFAULT_ACTIVITY_LOGGING: dict[str, object] = ActivityLoggingSettings().model_dump()


def _default_extra() -> dict[str, object]:
    return {
        "refundPolicy": copy.deepcopy(DEFAULT_REFUND_POLICY),
        "enrollmentPolicy": copy.deepcopy(DEFAULT_ENROLLMENT_POLICY),
        "paymentPolicy": copy.deepcopy(DEFAULT_PAYMENT_POLICY),
        "paymentGateway": copy.deepcopy(DEFAULT_PAYMENT_GATEWAY),
        "demoPolicy": copy.deepcopy(DEFAULT_DEMO_POLICY),
        "notifications": copy.deepcopy(DEFAULT_NOTIFICATIONS),
        "escalation": copy.deepcopy(DEFAULT_ESCALATION),
        "activityLogging": copy.deepcopy(DEFAULT_ACTIVITY_LOGGING),
    }


def available_email_providers(config: Settings) -> list[str]:
    """Provider choices. Selection validates the required credentials."""
    return available_providers()


def brevo_key_of(ws: WorkspaceSettings, config: Settings) -> str:
    stored = (ws.extra or {}).get("emailDelivery")
    key = stored.get("brevoApiKey") if isinstance(stored, dict) else None
    return str(key or config.brevo_api_key)


def get_workspace_settings(db: Session, settings: Settings) -> WorkspaceSettings:
    """Get-or-create the settings row for the default org. Config seeds it on
    first boot; from then on the DB is the source of truth."""
    row = db.scalar(
        select(WorkspaceSettings).where(WorkspaceSettings.org_id == DEFAULT_ORG_ID)
    )
    if row is not None:
        return row
    row = WorkspaceSettings(
        org_id=DEFAULT_ORG_ID,
        workspace_name=settings.workspace_name,
        support_email=settings.support_email,
        # Seed Brevo when its key exists so "I put the key in .env" means
        # email actually sends from the first boot, not "logged only".
        email_provider="brevo" if settings.brevo_api_key else "console",
        email_from_name=settings.email_from_name,
        email_from_address=settings.email_from_address,
        extra=_default_extra(),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def tags_of(ws: WorkspaceSettings) -> list[str]:
    stored = (ws.extra or {}).get("tags")
    return stored if isinstance(stored, list) else list(DEFAULT_TAGS)


def _section_of(ws: WorkspaceSettings, key: str, default: dict[str, object]) -> dict[str, object]:
    """Stored section merged over defaults so older rows gain new fields."""
    stored = (ws.extra or {}).get(key)
    merged = copy.deepcopy(default)
    if isinstance(stored, dict):
        merged.update(stored)
    return merged


def refund_policy_of(ws: WorkspaceSettings) -> dict[str, object]:
    return _section_of(ws, "refundPolicy", DEFAULT_REFUND_POLICY)


def enrollment_policy_of(ws: WorkspaceSettings) -> dict[str, object]:
    return _section_of(ws, "enrollmentPolicy", DEFAULT_ENROLLMENT_POLICY)


def payment_policy_of(ws: WorkspaceSettings) -> dict[str, object]:
    return _section_of(ws, "paymentPolicy", DEFAULT_PAYMENT_POLICY)


def payment_gateway_of(ws: WorkspaceSettings) -> dict[str, object]:
    return _section_of(ws, "paymentGateway", DEFAULT_PAYMENT_GATEWAY)


def payment_gateway_configured(gateway: dict[str, object]) -> bool:
    """A gateway is usable only with every Razorpay credential present."""
    if str(gateway.get("provider") or "none") != "razorpay":
        return False
    return all(
        str(gateway.get(field) or "").strip()
        for field in ("razorpayKeyId", "razorpayKeySecret", "razorpayWebhookSecret")
    )


def demo_policy_of(ws: WorkspaceSettings) -> dict[str, object]:
    return _section_of(ws, "demoPolicy", DEFAULT_DEMO_POLICY)


def notifications_of(ws: WorkspaceSettings) -> dict[str, object]:
    stored = (ws.extra or {}).get("notifications")
    merged = _section_of(ws, "notifications", DEFAULT_NOTIFICATIONS)
    if isinstance(stored, dict) and "refundStatusUpdated" in stored:
        for key in ("refundApproved", "refundRejected"):
            if key not in stored:
                merged[key] = bool(stored["refundStatusUpdated"])
    return NotificationSettings(**merged).model_dump()


def escalation_policy_of(ws: WorkspaceSettings) -> dict[str, object]:
    return _section_of(ws, "escalation", DEFAULT_ESCALATION)


def activity_logging_of(ws: WorkspaceSettings) -> dict[str, object]:
    return _section_of(ws, "activityLogging", DEFAULT_ACTIVITY_LOGGING)


def admin_settings_response(
    db: Session, ws: WorkspaceSettings, config: Settings
) -> AdminSettingsResponse:
    """Serialize the settings row + read-only server info into the wire shape."""
    refund = refund_policy_of(ws)
    enrollment_policy = enrollment_policy_of(ws)
    payment_policy = payment_policy_of(ws)
    payment_gateway = payment_gateway_of(ws)
    # Normalize so removed/unknown keys don't surface as inferred UI fields.
    demo_policy = DemoPolicySettings(**demo_policy_of(ws)).model_dump()
    notifications = notifications_of(ws)
    escalation_policy = EscalationPolicySettings(**escalation_policy_of(ws)).model_dump()
    activity_logging = ActivityLoggingSettings(**activity_logging_of(ws)).model_dump()
    updated_by = None
    if ws.updated_by:
        from kflow_api.services.auth import get_user_by_id  # avoids import cycle at module load

        updated_by = get_user_by_id(db, ws.updated_by)
    return AdminSettingsResponse(
        settings=AdminSettingsOut(
            workspaceName=ws.workspace_name,
            supportEmail=ws.support_email,
            tags=tags_of(ws),
            maskPhoneNumbers=bool((ws.extra or {}).get("maskPhoneNumbers", True)),
            maskEmailAddresses=bool((ws.extra or {}).get("maskEmailAddresses", True)),
            email=EmailSettingsOut(
                provider=ws.email_provider,
                fromName=ws.email_from_name,
                fromAddress=ws.email_from_address,
                brevoApiKeyConfigured=bool(brevo_key_of(ws, config)),
            ),
            refundPolicy=RefundPolicyOut(
                autoThreshold=int(refund.get("autoThreshold", 85)),
                highValue=int(refund.get("highValue", 10000)),
                windowDays=int(refund.get("windowDays", 7)),
                progressLimit=int(refund.get("progressLimit", 20)),
                processingDays=int(refund.get("processingDays", 5)),
                allowPartialRefunds=bool(refund.get("allowPartialRefunds", False)),
                requireProof=bool(refund.get("requireProof", True)),
            ),
            enrollmentPolicy=EnrollmentPolicySettings(**enrollment_policy),
            paymentPolicy=PaymentPolicySettings(**payment_policy),
            paymentGateway=PaymentGatewayOut(
                provider=str(payment_gateway.get("provider") or "none"),
                razorpayKeyId=str(payment_gateway.get("razorpayKeyId") or ""),
                razorpayKeySecretConfigured=bool(str(payment_gateway.get("razorpayKeySecret") or "").strip()),
                razorpayWebhookSecretConfigured=bool(
                    str(payment_gateway.get("razorpayWebhookSecret") or "").strip()
                ),
            ),
            demoPolicy=DemoPolicySettings(**demo_policy),
            notifications=NotificationSettings(**notifications),
            escalation=EscalationPolicySettings(**escalation_policy),
            activityLogging=ActivityLoggingSettings(**activity_logging),
            fieldSchema=PolicyFieldSchemaOut(
                refundPolicy=section_field_specs("refundPolicy", refund),
                enrollmentPolicy=section_field_specs("enrollmentPolicy", enrollment_policy),
                paymentPolicy=section_field_specs("paymentPolicy", payment_policy),
                demoPolicy=section_field_specs("demoPolicy", demo_policy),
                notifications=section_field_specs("notifications", notifications),
                escalation=section_field_specs("escalation", escalation_policy),
                activityLogging=section_field_specs("activityLogging", activity_logging),
            ),
        ),
        server=AdminServerInfoOut(
            kippsInboxUrl=config.kipps_inbox_url,
            apiPublicUrl=config.api_public_url,
            activeApiKeys=len(list_api_keys(db)),
            availableEmailProviders=available_email_providers(config),
            emailProviderOptions=[
                EmailProviderOptionOut(value="console", label="Log only (dev)"),
                EmailProviderOptionOut(value="brevo", label="Brevo", fields=[
                    EmailProviderFieldOut(key="brevoApiKey", label="API key", configured=bool(brevo_key_of(ws, config)))
                ]),
            ],
            emailConfigured=ws.email_provider == "brevo" and bool(brevo_key_of(ws, config)) and bool(ws.email_from_address),
            brevoConfigured=bool(brevo_key_of(ws, config)),
            paymentProvider=str(payment_gateway.get("provider") or "none"),
            paymentConfigured=payment_gateway_configured(payment_gateway),
            paymentWebhookUrl=config.payment_webhook_url,
        ),
        updatedAt=ws.updated_at,
        updatedByName=updated_by.name if updated_by else None,
    )


def apply_patch(
    db: Session,
    ws: WorkspaceSettings,
    patch: WorkspacePatchIn,
    *,
    actor_id: str,
    available_providers_list: list[str],
    brevo_configured: bool = False,
) -> None:
    """Apply a validated partial patch. Only keys the client actually sent are
    written, so a narrow PATCH never clobbers unrelated sections."""
    from kflow_api.services.activity import actor_from_id, record_activity
    from kflow_api.services.activity_settings import settings_snapshot

    before = settings_snapshot(ws)
    provided = patch.model_fields_set

    if patch.workspaceName is not None:
        ws.workspace_name = patch.workspaceName.strip() or ws.workspace_name

    if "supportEmail" in provided:
        ws.support_email = patch.supportEmail

    for field in ("maskPhoneNumbers", "maskEmailAddresses"):
        value = getattr(patch, field)
        if value is not None:
            ws.extra = {**(ws.extra or {}), field: value}

    if patch.tags is not None:
        cleaned: list[str] = []
        for raw in patch.tags:
            tag = raw.strip()
            if not tag or len(tag) > 60:
                raise ApiError(400, "VALIDATION_ERROR", "Tag names must be 1-60 characters")
            if not any(tag.lower() == existing.lower() for existing in cleaned):
                cleaned.append(tag)
        if not cleaned:
            raise ApiError(400, "VALIDATION_ERROR", "Keep at least one tag")
        if len(cleaned) > 64:
            raise ApiError(400, "VALIDATION_ERROR", "A workspace can have at most 64 tags")
        # Members assigned a removed tag lose it from their profile, and
        # kept tags are normalised to the vocabulary's current casing.
        vocab = {tag.lower(): tag for tag in cleaned}
        for profile in db.scalars(select(TeamProfile)):
            kept = [vocab[t.lower()] for t in (profile.assigned_tags or []) if t.lower() in vocab]
            if kept != (profile.assigned_tags or []):
                profile.assigned_tags = kept
        ws.extra = {
            **(ws.extra or {}),
            "tags": cleaned,
        }

    if patch.email is not None:
        if patch.email.provider not in available_providers_list:
            raise ApiError(
                400,
                "VALIDATION_ERROR",
                f"Unknown email provider {patch.email.provider!r}",
            )
        provided_key = (patch.email.brevoApiKey or "").strip()
        if patch.email.provider == "brevo" and not provided_key and not brevo_configured:
            raise ApiError(
                400,
                "VALIDATION_ERROR",
                "Brevo is not configured: add its API key in Email settings",
            )
        if provided_key:
            ws.extra = {**(ws.extra or {}), "emailDelivery": {"brevoApiKey": provided_key}}
        ws.email_provider = patch.email.provider
        if "fromName" in patch.email.model_fields_set:
            ws.email_from_name = (patch.email.fromName or "").strip() or None
        if "fromAddress" in patch.email.model_fields_set:
            ws.email_from_address = patch.email.fromAddress

    if patch.refundPolicy is not None:
        ws.extra = {
            **(ws.extra or {}),
            "refundPolicy": patch.refundPolicy.model_dump(),
        }

    for attr, key in (
        ("enrollmentPolicy", "enrollmentPolicy"),
        ("paymentPolicy", "paymentPolicy"),
        ("paymentGateway", "paymentGateway"),
        ("demoPolicy", "demoPolicy"),
        ("notifications", "notifications"),
        ("escalation", "escalation"),
        ("activityLogging", "activityLogging"),
    ):
        section = getattr(patch, attr)
        if section is not None:
            if attr == "paymentGateway":
                section = _merge_gateway_secrets(ws, section)
                _validate_payment_gateway_patch(section)
            ws.extra = {
                **(ws.extra or {}),
                key: section.model_dump(),
            }

    after = settings_snapshot(ws)
    changed = [key for key in before if before[key] != after[key]]
    if changed:
        record_activity(db, type="settings.updated", summary="Workspace settings updated",
                        actor=actor_from_id(db, actor_id), subject_type="settings", subject_id="workspace",
                        meta={"changedFields": changed})
    ws.updated_by = actor_id
    ws.updated_at = utcnow()
    db.commit()


def _merge_gateway_secrets(
    ws: WorkspaceSettings,
    section: PaymentGatewaySettings,
) -> PaymentGatewaySettings:
    """Keep stored credentials for fields the client did not send.

    The UI never receives secrets back, so saving a non-secret change must not
    blank them. An explicitly sent empty string still clears the value.
    """
    stored = payment_gateway_of(ws)
    sent = section.model_fields_set
    if "razorpayKeyId" not in sent and not section.razorpayKeyId:
        section.razorpayKeyId = str(stored.get("razorpayKeyId") or "")
    if "razorpayKeySecret" not in sent:
        section.razorpayKeySecret = str(stored.get("razorpayKeySecret") or "")
    if "razorpayWebhookSecret" not in sent:
        section.razorpayWebhookSecret = str(stored.get("razorpayWebhookSecret") or "")
    return section


def _validate_payment_gateway_patch(section: PaymentGatewaySettings) -> None:
    """Razorpay test-mode credentials must be complete before saving."""
    if section.provider != "razorpay":
        return
    key_id = section.razorpayKeyId.strip()
    if not key_id:
        raise ApiError(400, "VALIDATION_ERROR", "The Razorpay key id is required")
    if key_id.startswith("rzp_live_"):
        raise ApiError(
            400,
            "VALIDATION_ERROR",
            "Razorpay live keys are disabled; use a test key (rzp_test_...)",
        )
    if not key_id.startswith("rzp_test_"):
        raise ApiError(400, "VALIDATION_ERROR", "Razorpay key ids start with rzp_test_")
    if not section.razorpayKeySecret.strip():
        raise ApiError(400, "VALIDATION_ERROR", "The Razorpay key secret is required")
    if not section.razorpayWebhookSecret.strip():
        raise ApiError(
            400,
            "VALIDATION_ERROR",
            "The Razorpay webhook secret is required (Settings shows the webhook URL to configure)",
        )
