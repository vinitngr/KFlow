from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, EmailStr, Field

from kflow_api.schemas.auth import OkResponse, UserOut


class InviteUserRequest(BaseModel):
    email: EmailStr
    name: str = Field(min_length=1, max_length=120)
    role: str = Field(default="Member", min_length=1, max_length=40)


class InviteUserResponse(OkResponse):
    user: UserOut
    setupUrl: str | None = None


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
    welcome: bool
    rules: list[EscalationRuleIn] = Field(max_length=64)


class RefundPolicyIn(BaseModel):
    autoThreshold: int = Field(ge=50, le=100)
    highValue: int = Field(ge=0, le=100_000_000)
    windowDays: int = Field(ge=1, le=90)
    progressLimit: int = Field(ge=0, le=100)


class WorkspacePatchIn(BaseModel):
    workspaceName: str | None = Field(None, min_length=1, max_length=120)
    supportEmail: EmailStr | None = None
    tags: list[str] | None = None
    email: EmailSettingsIn | None = None
    escalation: EscalationSettingsIn | None = None
    refundPolicy: RefundPolicyIn | None = None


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
    rules: list[EscalationRuleOut]


class RefundPolicyOut(BaseModel):
    autoThreshold: int
    highValue: int
    windowDays: int
    progressLimit: int


class AdminSettingsOut(BaseModel):
    workspaceName: str
    supportEmail: str | None = None
    tags: list[str]
    email: EmailSettingsOut
    escalation: EscalationSettingsOut
    refundPolicy: RefundPolicyOut


class AdminServerInfoOut(BaseModel):
    """Read-only values owned by server configuration (env), never the DB."""

    webhookUrl: str
    kippsInboxUrl: str
    apiPublicUrl: str
    availableEmailProviders: list[str]
    brevoConfigured: bool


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
