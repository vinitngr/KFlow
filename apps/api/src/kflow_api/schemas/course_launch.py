"""Admin request and delivery status for the course launch template."""

from datetime import date

from pydantic import BaseModel, Field


class CourseLaunchRequest(BaseModel):
    idempotencyKey: str = Field(min_length=1, max_length=100)
    entryIds: list[str] = Field(min_length=1, max_length=500)
    earlyBirdUntil: date


class CourseLaunchRecipientOut(BaseModel):
    entryId: str
    status: str


class CourseLaunchOut(BaseModel):
    idempotencyKey: str
    recipients: list[CourseLaunchRecipientOut]
    accepted: int
    alreadySent: int
    uncertain: int


class CourseLaunchStatusOut(BaseModel):
    recipients: list[CourseLaunchRecipientOut]
