"""Contact request/response models.

A contact is one person regardless of channel; course membership lives in
enrollments, so a contact response carries lightweight course references
instead of nested course objects.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field

from kflow_api.schemas.auth import OkResponse
from kflow_api.schemas.tags import TagOut

ContactSource = Literal["chat", "order", "demo", "manual", "waitlist"]


class ContactEnrollmentOut(BaseModel):
    # Enrollment id — the same id the course learner list exposes.
    id: str
    courseId: str
    courseTitle: str
    batchId: str | None = None
    batchName: str | None = None
    status: str
    progress: int
    enrolledAt: datetime


class ContactOut(BaseModel):
    id: str
    name: str
    phone: str
    email: str | None = None
    source: str
    createdAt: datetime
    enrollments: list[ContactEnrollmentOut] = Field(default_factory=list)
    tags: list[TagOut] = Field(default_factory=list)
    kippsContactId: str | None = None
    kippsSyncedAt: datetime | None = None


class ContactListResponse(OkResponse):
    contacts: list[ContactOut]
    total: int
    limit: int
    offset: int


class ContactDetailResponse(OkResponse):
    contact: ContactOut


class ContactCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    phone: str = Field(min_length=5, max_length=40)
    email: EmailStr | None = None
    source: ContactSource = "manual"
