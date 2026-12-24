"""Internal issue report tool (Kipps -> KFlow).

Lets the agent flag broken data/links/tool failures for the team without
surfacing internal details to the learner.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from kflow_db import ApiKey
from sqlalchemy.orm import Session

from kflow_api.plugins.dependencies import get_db, require_tool_key, tool_phone_from_request
from kflow_api.schemas.internal_issues import ToolInternalIssueRequest, ToolInternalIssueResult
from kflow_api.services.activity import KIPPS_ACTOR, record_activity

router = APIRouter(tags=["tools"])


@router.post(
    "/report_issue",
    response_model=ToolInternalIssueResult,
    operation_id="report_internal_issue",
    summary="Report an internal issue for team review",
)
def report_internal_issue(
    payload: ToolInternalIssueRequest,
    request: Request,
    key: ApiKey = Depends(require_tool_key),
    db: Session = Depends(get_db),
) -> ToolInternalIssueResult:
    phone = tool_phone_from_request(request) or payload.phone
    summary = payload.issue.strip()
    if len(summary) > 160:
        summary = summary[:157].rstrip() + "..."
    event = record_activity(
        db,
        type="internal.issue_reported",
        summary=f"Agent reported issue: {summary}",
        actor=KIPPS_ACTOR,
        subject_type="course" if payload.courseId else ("contact" if phone else None),
        subject_id=payload.courseId or phone,
        subject_label=payload.courseId or phone,
        meta={
            "issue": payload.issue.strip(),
            "category": payload.category,
            "severity": payload.severity,
            "courseId": payload.courseId,
            "batchId": payload.batchId,
            "phone": phone,
            "source": "kipps_tool",
        },
        severity="error" if payload.severity == "high" else "warning",
        commit=True,
    )
    ref = getattr(event, "id", None) or "logged"
    return ToolInternalIssueResult(
        reference=str(ref),
        message=(
            f"Internal issue reported (ref: {ref}). "
            "The team can review it in KFlow activity. Continue helping the learner."
        ),
    )
