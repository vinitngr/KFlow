from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, EmailStr, Field

from kflow_api.schemas.auth import OkResponse

# Role values allowed on the wire. "Owner" is never settable — it only comes
# from server bootstrap.
ROLES_IN = ("Admin", "Manager", "Member")


class TeamMemberOut(BaseModel):
    id: str
    email: EmailStr
    name: str
    role: str
    hue: str | None = None
    status: str  # active | pending | disabled
    # Personal presence — the member's own escalation switch.
    available: bool = True
    tags: list[str]
    capacity: int
    rating: float
    avgPickupSeconds: int | None = None
    handledTotal: int
    isActive: bool
    invitedByName: str | None = None
    invitedAt: datetime | None = None
    lastLoginAt: datetime | None = None
    createdAt: datetime


class TeamListResponse(OkResponse):
    members: list[TeamMemberOut]
    # The workspace tag vocabulary, so the dashboard's tag picker needs no
    # second fetch and can never offer an unknown tag.
    tags: list[str]
    viewerRole: str


class TeamInviteRequest(BaseModel):
    email: EmailStr
    name: str = Field(min_length=1, max_length=120)
    role: str = Field(default="Member", min_length=1, max_length=40)
    tags: list[str] = Field(default_factory=list, max_length=64)
    capacity: int = Field(default=6, ge=1, le=99)


class TeamInviteResponse(OkResponse):
    member: TeamMemberOut
    # Dev convenience only (expose_password_links); production sends the link
    # by email and never returns it.
    setupUrl: str | None = None
    emailSent: bool = False
    emailDetail: str = ""


class TeamPatchRequest(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=120)
    role: str | None = Field(None, min_length=1, max_length=40)
    status: str | None = Field(None, pattern="^(active|disabled)$")
    # Self-service only: a member flips their own availability, never someone else's.
    available: bool | None = None
    tags: list[str] | None = Field(None, max_length=64)
    capacity: int | None = Field(None, ge=1, le=99)


class TeamPatchResponse(OkResponse):
    member: TeamMemberOut


class TeamRemoveResponse(OkResponse):
    removedEmail: str


class TeamResendResponse(OkResponse):
    emailSent: bool = False
    emailDetail: str = ""
    setupUrl: str | None = None
