from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, EmailStr, Field

from kflow_api.schemas.auth import OkResponse
from kflow_api.schemas.settings_policies import (
    DemoPolicySettings,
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


class EscalationRuleIn(BaseModel):
    tag: str = Field(min_length=1, max_length=60)
    sla: int = Field(ge=1, le=600)


class EscalationSettingsIn(BaseModel):
    reroute: bool
    welcome: bool = True
    leaveNotice: bool = True
    waitingNotice: bool = True
    maxReroutes: int = Field(3, ge=0, le=20)
    autoReassignWhenOffline: bool = True
    notifyAssigneeEmail: bool = True
    notifyAssigneeWhatsapp: bool = False
    rules: list[EscalationRuleIn] = Field(max_length=64)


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
    email: EmailSettingsIn | None = None
    escalation: EscalationSettingsIn | None = None
    refundPolicy: RefundPolicyIn | None = None
    enrollmentPolicy: EnrollmentPolicySettings | None = None
    paymentPolicy: PaymentPolicySettings | None = None
    paymentGateway: PaymentGatewaySettings | None = None
    demoPolicy: DemoPolicySettings | None = None
    notifications: NotificationSettings | None = None


class EmailSettingsOut(BaseModel):
    provider: str
    fromName: str | None = None
    fromAddress: str | None = None


class EscalationRuleOut(BaseModel):
    tag: str
    sla: int


class EscalationSettingsOut(BaseModel):
    reroute: bool
    welcome: bool
    leaveNotice: bool = True
    waitingNotice: bool = True
    maxReroutes: int = 3
    autoReassignWhenOffline: bool = True
    notifyAssigneeEmail: bool = True
    notifyAssigneeWhatsapp: bool = False
    rules: list[EscalationRuleOut]


class RefundPolicyOut(BaseModel):
    autoThreshold: int
    highValue: int
    windowDays: int
    progressLimit: int
    processingDays: int = 5
    allowPartialRefunds: bool = False
    requireProof: bool = True


class PolicyFieldSchemaOut(BaseModel):
    escalation: list[SettingFieldSpec]
    refundPolicy: list[SettingFieldSpec]
    enrollmentPolicy: list[SettingFieldSpec]
    paymentPolicy: list[SettingFieldSpec]
    demoPolicy: list[SettingFieldSpec]
    notifications: list[SettingFieldSpec]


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
    email: EmailSettingsOut
    escalation: EscalationSettingsOut
    refundPolicy: RefundPolicyOut
    enrollmentPolicy: EnrollmentPolicySettings
    paymentPolicy: PaymentPolicySettings
    paymentGateway: PaymentGatewayOut
    demoPolicy: DemoPolicySettings
    notifications: NotificationSettings
    fieldSchema: PolicyFieldSchemaOut


class AdminServerInfoOut(BaseModel):
    """Read-only values owned by server configuration (env), never the DB."""

    webhookUrl: str
    kippsInboxUrl: str
    apiPublicUrl: str
    availableEmailProviders: list[str]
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
