from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, EmailStr, Field

from kflow_api.schemas.auth import OkResponse
from kflow_api.schemas.settings_policies import (
    ActivityLoggingSettings,
    DemoPolicySettings,
    EscalationPolicySettings,
    EnrollmentPolicySettings,
    NotificationSettings,
    PaymentGatewaySettings,
    PaymentPolicySettings,
    SettingFieldSpec,
)


# --- Settings ------------------------------------------------------------


class EmailSettingsIn(BaseModel):
    provider: str = Field(min_length=1, max_length=40)
    fromName: str | None = Field(None, max_length=120)
    fromAddress: EmailStr | None = None
    brevoApiKey: str | None = Field(None, max_length=300)


class RefundPolicyIn(BaseModel):
    autoThreshold: int = Field(ge=50, le=100)
    highValue: int = Field(ge=0, le=100_000_000)
    windowDays: int = Field(ge=1, le=90)
    progressLimit: int = Field(ge=0, le=100)
    processingDays: int = Field(5, ge=1, le=60)
    allowPartialRefunds: bool = False
    requireProof: bool = True


class WorkspacePatchIn(BaseModel):
    workspaceName: str | None = Field(None, min_length=1, max_length=120)
    supportEmail: EmailStr | None = None
    tags: list[str] | None = None
    maskPhoneNumbers: bool | None = None
    maskEmailAddresses: bool | None = None
    email: EmailSettingsIn | None = None
    refundPolicy: RefundPolicyIn | None = None
    enrollmentPolicy: EnrollmentPolicySettings | None = None
    paymentPolicy: PaymentPolicySettings | None = None
    paymentGateway: PaymentGatewaySettings | None = None
    demoPolicy: DemoPolicySettings | None = None
    notifications: NotificationSettings | None = None
    escalation: EscalationPolicySettings | None = None
    activityLogging: ActivityLoggingSettings | None = None


class EmailSettingsOut(BaseModel):
    provider: str
    fromName: str | None = None
    fromAddress: str | None = None
    brevoApiKeyConfigured: bool = False


class EmailProviderFieldOut(BaseModel):
    key: str
    label: str
    secret: bool = True
    configured: bool = False


class EmailProviderOptionOut(BaseModel):
    value: str
    label: str
    fields: list[EmailProviderFieldOut] = Field(default_factory=list)


class RefundPolicyOut(BaseModel):
    autoThreshold: int
    highValue: int
    windowDays: int
    progressLimit: int
    processingDays: int = 5
    allowPartialRefunds: bool = False
    requireProof: bool = True


class PolicyFieldSchemaOut(BaseModel):
    refundPolicy: list[SettingFieldSpec]
    enrollmentPolicy: list[SettingFieldSpec]
    paymentPolicy: list[SettingFieldSpec]
    demoPolicy: list[SettingFieldSpec]
    notifications: list[SettingFieldSpec]
    escalation: list[SettingFieldSpec]
    activityLogging: list[SettingFieldSpec]


class PaymentGatewayOut(BaseModel):
    """Org-owned gateway credentials. Secrets are never returned."""

    provider: str
    razorpayKeyId: str
    razorpayKeySecretConfigured: bool
    razorpayWebhookSecretConfigured: bool


class AdminSettingsOut(BaseModel):
    workspaceName: str
    supportEmail: str | None = None
    tags: list[str]
    maskPhoneNumbers: bool
    maskEmailAddresses: bool
    email: EmailSettingsOut
    refundPolicy: RefundPolicyOut
    enrollmentPolicy: EnrollmentPolicySettings
    paymentPolicy: PaymentPolicySettings
    paymentGateway: PaymentGatewayOut
    demoPolicy: DemoPolicySettings
    notifications: NotificationSettings
    escalation: EscalationPolicySettings
    activityLogging: ActivityLoggingSettings
    fieldSchema: PolicyFieldSchemaOut


class AdminServerInfoOut(BaseModel):
    """Read-only values owned by server configuration (env), never the DB."""

    kippsInboxUrl: str
    apiPublicUrl: str
    activeApiKeys: int
    availableEmailProviders: list[str]
    emailProviderOptions: list[EmailProviderOptionOut] = Field(default_factory=list)
    emailConfigured: bool = False
    brevoConfigured: bool
    # Payment gateway: which provider the workspace configured (DB), whether it
    # is usable, and the webhook URL Razorpay must be pointed at.
    paymentProvider: str
    paymentConfigured: bool
    paymentWebhookUrl: str


class AdminSettingsResponse(OkResponse):
    settings: AdminSettingsOut
    server: AdminServerInfoOut
    updatedAt: datetime | None = None
    updatedByName: str | None = None


class TestEmailRequest(BaseModel):
    to: EmailStr | None = None


class TestEmailResponse(OkResponse):
    provider: str
    delivered: bool = False
    detail: str = ""


class ApiKeyOut(BaseModel):
    id: str
    name: str
    prefix: str
    createdAt: datetime
    lastUsedAt: datetime | None = None
    revokedAt: datetime | None = None


class ApiKeyListResponse(OkResponse):
    keys: list[ApiKeyOut]


class ApiKeyCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)


class ApiKeyCreateResponse(OkResponse):
    """The raw token is returned exactly once, here and nowhere else."""

    key: ApiKeyOut
    token: str


class ApiKeyRevokeResponse(OkResponse):
    key: ApiKeyOut


class LogoUploadResponse(OkResponse):
    logoUrl: str
    updatedAt: datetime
