from __future__ import annotations

from pydantic import BaseModel, EmailStr, Field


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class PasswordTokenRequest(BaseModel):
    token: str = Field(min_length=20, max_length=256)
    password: str = Field(min_length=8, max_length=128)


class UserOut(BaseModel):
    id: str
    email: EmailStr
    name: str
    role: str
    hue: str | None = None


class AuthResponse(BaseModel):
    ok: bool = True
    user: UserOut


class OkResponse(BaseModel):
    ok: bool = True


class ForgotPasswordResponse(OkResponse):
    # Development-only convenience. Never populate this in production.
    resetUrl: str | None = None
