"""Demo class policy and joiner decisions.

Demo joiners are prospects, not enrolled learners. The admin can change the
policy, register a prospect, and decide approve / waitlist / reject / attended.
No WhatsApp or Kipps call is made from here.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from kflow_api.plugins.dependencies import get_db, require_admin
from kflow_api.schemas.course_inputs import (
    DemoDecisionRequest,
    DemoJoinerCreateRequest,
    DemoPatchRequest,
)
from kflow_api.schemas.course_outputs import DemoJoinerResponse, DemoResponse
from kflow_api.services import course_demo as demo_service
from kflow_api.services import courses as course_service
from kflow_api.services.auth import AuthenticatedUser
from kflow_api.services.course_serializers import demo_joiner_out, demo_out

router = APIRouter(tags=["courses"])


@router.patch("/courses/{course_id}/demo", response_model=DemoResponse)
def patch_demo(
    course_id: str,
    payload: DemoPatchRequest,
    actor: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> DemoResponse:
    """Update demo enabled/cap/capacity/Meet link/next session."""
    course = course_service.course_or_404(db, course_id)
    course = demo_service.patch_demo(db, course, payload)
    return DemoResponse(demo=demo_out(course, demo_service.list_joiners(db, course.id)))


@router.post(
    "/courses/{course_id}/demo/joiners",
    response_model=DemoJoinerResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_joiner(
    course_id: str,
    payload: DemoJoinerCreateRequest,
    actor: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> DemoJoinerResponse:
    """Register a prospect for the demo class (usually mirrored from WhatsApp)."""
    course = course_service.course_or_404(db, course_id)
    joiner = demo_service.register_joiner(db, course, payload)
    return DemoJoinerResponse(joiner=demo_joiner_out(joiner))


@router.post(
    "/courses/{course_id}/demo/joiners/{joiner_id}/decision",
    response_model=DemoJoinerResponse,
)
def decide_joiner(
    course_id: str,
    joiner_id: str,
    payload: DemoDecisionRequest,
    actor: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> DemoJoinerResponse:
    """Approve, waitlist, reject, or mark a prospect as having attended."""
    course = course_service.course_or_404(db, course_id)
    joiner = demo_service.joiner_or_404(db, course_id, joiner_id)
    joiner = demo_service.decide_joiner(db, course, joiner, payload)
    return DemoJoinerResponse(joiner=demo_joiner_out(joiner))
