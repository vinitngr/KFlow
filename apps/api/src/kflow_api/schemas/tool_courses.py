"""Agent-facing course lookup shapes (Kipps -> KFlow).

Both tools are read-only and live-courses-only. Responses are compact plain
text in the `{ok, result}` shape the Kipps function JSON expects.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ToolSearchCoursesRequest(BaseModel):
    query: str | None = Field(default=None, max_length=200)
    mode: str | None = Field(default=None, max_length=40)
    level: str | None = Field(default=None, max_length=40)
    category: str | None = Field(default=None, max_length=40)


class ToolGetCourseRequest(BaseModel):
    courseId: str = Field(min_length=1, max_length=36)
    section: Literal["overview", "batches", "syllabus", "demo", "all"] = "overview"


class ToolSearchCoursesResponse(BaseModel):
    ok: bool = True
    result: str


class ToolGetCourseResponse(BaseModel):
    ok: bool = True
    result: str
