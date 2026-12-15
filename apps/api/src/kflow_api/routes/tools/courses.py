"""Kipps course lookup tools (our inbound contract).

Read-only and API-key guarded. Kipps uses these to answer "what does this
course cost / when does it run / is there a demo", without seeing learner data.
No outbound Kipps call is made from these tools.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from kflow_db import ApiKey
from sqlalchemy.orm import Session

from kflow_api.plugins.dependencies import get_db, require_tool_key
from kflow_api.schemas.tool_courses import (
    ToolCourseDetailResponse,
    ToolCourseListResponse,
)
from kflow_api.services import tool_courses as tool_service

router = APIRouter()


@router.get(
    "/courses",
    response_model=ToolCourseListResponse,
    operation_id="tool_list_courses",
    summary="List live courses",
    description="Published courses only. Draft courses are never offered to a learner.",
)
def list_courses(
    key: ApiKey = Depends(require_tool_key),
    db: Session = Depends(get_db),
) -> ToolCourseListResponse:
    return tool_service.tool_course_list_out(db)


@router.get(
    "/courses/{course_id}",
    response_model=ToolCourseDetailResponse,
    operation_id="tool_get_course",
    summary="Get one live course",
    description=(
        "Full agent view: batches with seats left, demo policy and Meet link, "
        "syllabus modules, and file metadata."
    ),
)
def get_course(
    course_id: str,
    key: ApiKey = Depends(require_tool_key),
    db: Session = Depends(get_db),
) -> ToolCourseDetailResponse:
    course = tool_service.live_course_or_404(db, course_id)
    return tool_service.tool_course_detail_out(db, course)
