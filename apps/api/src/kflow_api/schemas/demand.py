"""Wire schemas for demand capture (Kipps tool) and the admin demand radar."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator


class ToolDemandRequest(BaseModel):
    """Learner name/email are NOT accepted here: phone maps to `contacts` on
    the backend, so the agent only sends the ask + optional preferences."""

    topic: str = Field(min_length=2, max_length=200)
    phone: str | None = Field(default=None, max_length=40)
    preferredMode: str | None = Field(default=None, max_length=40)
    level: str | None = Field(default=None, max_length=40)
    budgetMin: int | None = Field(default=None, ge=0)
    budgetMax: int | None = Field(default=None, ge=0)
    notes: str | None = Field(default=None, max_length=1000)
    interestLevel: Literal["casual", "warm", "high"] | None = None
    source: str | None = Field(default=None, max_length=120)
    conversationId: str | None = Field(default=None, max_length=120)

    @field_validator("interestLevel", "preferredMode", "level", "notes", "source", "conversationId", "phone", "budgetMin", "budgetMax", mode="before")
    @classmethod
    def _empty_to_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value


class ToolDemandMatchedCourseOut(BaseModel):
    id: str
    title: str
    status: str
    price: int
    mode: str
    tags: list[str] = Field(default_factory=list)


class ToolDemandResponse(BaseModel):
    action: str
    demandId: str | None = None
    topic: str
    status: str | None = None
    asks: int = 0
    askCount: int = 1
    interestLevel: str | None = None
    waitlistCount: int = 0
    addedToWaitlist: bool = False
    matchedCourse: ToolDemandMatchedCourseOut | None = None
    summary: str


class DemandEntryOut(BaseModel):
    id: str
    contactId: str | None = None
    learnerName: str | None = None
    phone: str | None = None
    email: str | None = None
    format: str | None = None
    level: str | None = None
    budgetMin: int | None = None
    budgetMax: int | None = None
    notes: str | None = None
    askedTopic: str | None = None
    source: str | None = None
    conversationId: str | None = None
    askCount: int = 1
    interestLevel: str = "casual"
    tags: list[str] = Field(default_factory=list)
    createdAt: str
    updatedAt: str


class DemandSignalOut(BaseModel):
    id: str
    topic: str
    normalizedKey: str
    keywords: list[str] = Field(default_factory=list)
    category: str
    format: str | None = None
    level: str | None = None
    budgetMin: int | None = None
    budgetMax: int | None = None
    suggestedPrice: int = 0
    currency: str = "INR"
    status: str
    asks: int
    waitlistCount: int
    potentialRevenue: int
    trendPct: int = 0
    spark: list[int] = Field(default_factory=list)
    linkedCourseId: str | None = None
    waitlist: list[DemandEntryOut] = Field(default_factory=list)
    createdAt: str
    updatedAt: str


class DemandDayOut(BaseModel):
    date: str
    asks: int
    waitlist: int


class DemandSummaryOut(BaseModel):
    totalTopics: int
    totalAsks: int
    totalWaitlist: int
    potentialRevenue: int
    byStatus: dict[str, int] = Field(default_factory=dict)
    daily: list[DemandDayOut] = Field(default_factory=list)


class DemandListResponse(BaseModel):
    demand: list[DemandSignalOut]
    summary: DemandSummaryOut


class DemandUpdateRequest(BaseModel):
    status: str | None = None
    topic: str | None = Field(default=None, max_length=200)
    category: str | None = Field(default=None, max_length=40)
    format: str | None = Field(default=None, max_length=40)
    level: str | None = Field(default=None, max_length=40)
    budgetMin: int | None = Field(default=None, ge=0)
    budgetMax: int | None = Field(default=None, ge=0)
    linkedCourseId: str | None = Field(default=None, max_length=36)


class DemandDeletedResponse(BaseModel):
    removedId: str
