from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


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
    courseId: str | None = Field(default=None, min_length=1, max_length=36)
    batchId: str | None = Field(default=None, min_length=1, max_length=36)
    phone: str | None = Field(default=None, min_length=5, max_length=40)


class ToolInternalIssueResult(BaseModel):
    ok: Literal[True] = True
    result: str
