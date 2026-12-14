from __future__ import annotations

from pydantic import BaseModel, EmailStr, Field

from kflow_api.schemas.auth import OkResponse, UserOut


class InviteUserRequest(BaseModel):
    email: EmailStr
    name: str = Field(min_length=1, max_length=120)
    role: str = Field(default="Member", min_length=1, max_length=40)


class InviteUserResponse(OkResponse):
    user: UserOut
    setupUrl: str | None = None
