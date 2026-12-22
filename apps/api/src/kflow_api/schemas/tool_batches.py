"""Our inbound batch details + class access contract."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


BatchSection = Literal["overview", "schedule", "holidays", "seats", "access", "all"]


class ToolBatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    batchId: str = Field(min_length=1, max_length=36)
    phone: str | None = Field(default=None, min_length=5, max_length=40)
    section: BatchSection = "overview"


class ToolBatchResponse(BaseModel):
    ok: bool = True
    result: str
