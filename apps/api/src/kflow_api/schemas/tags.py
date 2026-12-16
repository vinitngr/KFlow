"""Tag request/response models for the admin dashboard."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from kflow_api.schemas.auth import OkResponse


class TagOut(BaseModel):
    id: str
    name: str
    slug: str
    type: str
    kippsTagId: str | None = None
    createdAt: datetime


class TagListResponse(OkResponse):
    tags: list[TagOut]


class TagDetailResponse(OkResponse):
    tag: TagOut


class TagCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    # Optional override; otherwise derived from the display name.
    slug: str | None = Field(default=None, max_length=200)


class TagDeletedResponse(OkResponse):
    removedId: str


class ContactTagAssignRequest(BaseModel):
    tagId: str = Field(min_length=1, max_length=36)


class SyncPullOut(BaseModel):
    created: int = 0
    updated: int = 0
    tagsImported: int = 0


class SyncSummaryOut(BaseModel):
    pulled: SyncPullOut = Field(default_factory=SyncPullOut)
    pushed: int = 0
    failed: int = 0
    skipped: bool = False


class ContactSyncResponse(OkResponse):
    summary: SyncSummaryOut
