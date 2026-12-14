from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class PasswordTokenRequest(BaseModel):
    token: str = Field(min_length=20, max_length=256)
    password: str = Field(min_length=8, max_length=128)


class ChangePasswordRequest(BaseModel):
    currentPassword: str = Field(min_length=1, max_length=128)
    newPassword: str = Field(min_length=8, max_length=128)


class UpdateProfileRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)


class ClaimOwnerRequest(BaseModel):
    token: str = Field(min_length=16, max_length=256)
    email: EmailStr
    name: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=8, max_length=128)


class ClaimOwnerStatusResponse(BaseModel):
    valid: bool


class UserOut(BaseModel):
    id: str
    email: EmailStr
    name: str
    role: str
    hue: str | None = None
    # Populated on /api/auth/me; login keeps the minimal shape.
    isActive: bool | None = None
    available: bool | None = None
    createdAt: datetime | None = None
    updatedAt: datetime | None = None
    lastLoginAt: datetime | None = None


class WorkspaceOut(BaseModel):
    """Branding info every signed-in page needs (name + logo, no secrets)."""

    name: str
    logoUrl: str | None = None


class AuthResponse(BaseModel):
    ok: bool = True
    user: UserOut
    workspace: WorkspaceOut | None = None


class OkResponse(BaseModel):
    ok: bool = True


class ForgotPasswordResponse(OkResponse):
    # Development-only convenience. Never populate this in production.
    resetUrl: str | None = None


class SessionOut(BaseModel):
    id: str
    createdAt: datetime
    expiresAt: datetime
    current: bool = False


class SessionListResponse(OkResponse):
    sessions: list[SessionOut]


class RevokeOthersResponse(OkResponse):
    revoked: int
