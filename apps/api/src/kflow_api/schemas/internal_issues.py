from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ToolInternalIssueRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    issue: str = Field(min_length=10, max_length=2000)
    category: Literal[
        "course_info",
        "meet_link",
        "payment",
        "enrollment",
        "tool_error",
        "other",
    ]
    severity: Literal["low", "normal", "high"] = "normal"
    courseId: str | None = Field(default=None, max_length=36)
    batchId: str | None = Field(default=None, max_length=36)
    phone: str | None = Field(default=None, max_length=40)

    @field_validator("courseId", "batchId", "phone", mode="before")
    @classmethod
    def _blank_to_none(cls, value):
        if isinstance(value, str) and not value.strip():
            return None
        return value.strip() if isinstance(value, str) else value


class ToolInternalIssueResult(BaseModel):
    ok: Literal[True] = True
    outcome: str = "reported"
    reference: str | None = None
    message: str
