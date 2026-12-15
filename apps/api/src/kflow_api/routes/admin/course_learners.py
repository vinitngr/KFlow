"""Learners, batch assignment, and attendance.

A learner is an enrollment (contact + course). Mentors mark attendance per
learner per day from the admin panel; the Meet import is a stub until the real
contract is confirmed.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from kflow_api.plugins.dependencies import get_db, require_admin
from kflow_api.schemas.course_inputs import (
    AttendanceUpsertRequest,
    EnrollmentCreateRequest,
    LearnerBatchAssignRequest,
)
from kflow_api.schemas.course_outputs import AttendanceSyncResponse, LearnerResponse
from kflow_api.services import course_learners as learner_service
from kflow_api.services import courses as course_service
from kflow_api.services.auth import AuthenticatedUser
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
) -> LearnerResponse:
    """Enroll a learner. The contact is reused when the phone already exists."""
    course = course_service.course_or_404(db, course_id)
    enrollment = learner_service.enroll_learner(db, course, payload)
    return LearnerResponse(learner=learner_detail(db, enrollment))


@router.patch("/courses/{course_id}/learners/{learner_id}/batch", response_model=LearnerResponse)
def assign_batch(
    course_id: str,
    learner_id: str,
    payload: LearnerBatchAssignRequest,
    actor: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> LearnerResponse:
    """Assign, move, or clear (batchId=null) the learner's cohort."""
    course = course_service.course_or_404(db, course_id)
    enrollment = learner_service.learner_or_404(db, course_id, learner_id)
    enrollment = learner_service.assign_batch(db, course, enrollment, payload.batchId)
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
) -> LearnerResponse:
    """Mark one learner for one day: `present`, `absent`, or `excused`."""
    batch = course_service.batch_or_404(db, course_id, batch_id)
    enrollment = learner_service.upsert_attendance(db, batch, payload)
    return LearnerResponse(learner=learner_detail(db, enrollment))


@router.post(
    "/courses/{course_id}/batches/{batch_id}/sync-attendance",
    response_model=AttendanceSyncResponse,
)
def sync_attendance(
    course_id: str,
    batch_id: str,
    actor: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AttendanceSyncResponse:
    """Manual stub: records the attempt, marks nobody.

    Google Meet join-log import is blocked on a confirmed Meet contract; this
    endpoint exists so the dashboard can show the last attempt time without
    pretending attendance was imported."""
    course = course_service.course_or_404(db, course_id)
    course_service.batch_or_404(db, course_id, batch_id)
    course = learner_service.sync_attendance_stub(db, course)
    return AttendanceSyncResponse(
        syncedAt=course.last_meet_sync_at,
        detail="Meet attendance import is not configured yet; no marks were written.",
        course=course_out(db, course),
    )
