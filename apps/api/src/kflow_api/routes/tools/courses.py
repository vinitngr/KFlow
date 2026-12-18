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
    ToolGetCourseRequest,
    ToolGetCourseResponse,
    ToolSearchCoursesRequest,
    ToolSearchCoursesResponse,
)
from kflow_api.services import tool_courses as tool_service

router = APIRouter()


@router.post(
    "/courses/search",
    response_model=ToolSearchCoursesResponse,
    operation_id="tool_search_courses",
    summary="Search live courses",
    description=(
        "Rank up to 5 live courses by topic/query. `mode` is a hard filter; "
        "`level` and `category` are soft ranking hints. Returns compact text."
    ),
)
def search_courses(
    payload: ToolSearchCoursesRequest,
    key: ApiKey = Depends(require_tool_key),
    db: Session = Depends(get_db),
) -> ToolSearchCoursesResponse:
    return tool_service.search_courses(db, payload)


@router.post(
    "/courses/get",
    response_model=ToolGetCourseResponse,
    operation_id="tool_get_course",
    summary="Get one live course section",
    description=(
        "Fetch one compact section (overview, batches, syllabus, demo, or all) "
        "for a live course. Never returns files, learner data, or Meet URLs."
    ),
)
def get_course(
    payload: ToolGetCourseRequest,
    key: ApiKey = Depends(require_tool_key),
    db: Session = Depends(get_db),
) -> ToolGetCourseResponse:
    course = tool_service.live_course_or_404(db, payload.courseId)
    return tool_service.get_course_result(db, course, payload.section)
