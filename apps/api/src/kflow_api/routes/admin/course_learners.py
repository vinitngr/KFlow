"""Learners, batch assignment, and attendance.

A learner is an enrollment (contact + course). Mentors mark attendance per
learner per day from the admin panel; the Meet import is a stub until the real
contract is confirmed.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from kflow_api.config import Settings
from kflow_api.plugins.dependencies import get_db, get_settings, require_admin
from kflow_api.schemas.course_inputs import (
    AttendanceUpsertRequest,
    EnrollmentCreateRequest,
    LearnerBatchAssignRequest,
)
from kflow_api.schemas.course_outputs import LearnerResponse
from kflow_api.services import course_learners as learner_service
from kflow_api.services import courses as course_service
from kflow_api.services.activity import actor_from_user
from kflow_api.services.auth import AuthenticatedUser
from kflow_api.services.settings import enrollment_policy_of, get_workspace_settings
from kflow_api.services.course_serializers import course_out, learner_detail

router = APIRouter(tags=["courses"])


@router.post(
    "/courses/{course_id}/learners",
    response_model=LearnerResponse,
    status_code=status.HTTP_201_CREATED,
)
def enroll_learner(
    course_id: str,
    payload: EnrollmentCreateRequest,
    actor: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
    config: Settings = Depends(get_settings),
) -> LearnerResponse:
    """Enroll a learner. The contact is reused when the phone already exists."""
    course = course_service.course_or_404(db, course_id)
    policy = enrollment_policy_of(get_workspace_settings(db, config))
    enrollment = learner_service.enroll_learner(db, course, payload, policy=policy, config=config, actor=actor_from_user(actor))
    return LearnerResponse(learner=learner_detail(db, enrollment))


@router.patch("/courses/{course_id}/learners/{learner_id}/batch", response_model=LearnerResponse)
def assign_batch(
    course_id: str,
    learner_id: str,
    payload: LearnerBatchAssignRequest,
    actor: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
    config: Settings = Depends(get_settings),
) -> LearnerResponse:
    """Assign, move, or clear (batchId=null) the learner's cohort."""
    course = course_service.course_or_404(db, course_id)
    enrollment = learner_service.learner_or_404(db, course_id, learner_id)
    enrollment = learner_service.assign_batch(
        db, course, enrollment, payload.batchId, config=config, actor=actor_from_user(actor)
    )
    return LearnerResponse(learner=learner_detail(db, enrollment))


@router.post(
    "/courses/{course_id}/batches/{batch_id}/attendance",
    response_model=LearnerResponse,
)
def upsert_attendance(
    course_id: str,
    batch_id: str,
    payload: AttendanceUpsertRequest,
    actor: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
    config: Settings = Depends(get_settings),
) -> LearnerResponse:
    """Mark one learner for one day: `present`, `absent`, or `excused`."""
    batch = course_service.batch_or_404(db, course_id, batch_id)
    policy = enrollment_policy_of(get_workspace_settings(db, config))
    enrollment = learner_service.upsert_attendance(db, batch, payload, policy=policy)
    return LearnerResponse(learner=learner_detail(db, enrollment))
