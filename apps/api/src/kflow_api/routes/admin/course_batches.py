"""Batch and leave-date management for a course.

Each batch owns its calendar, timing, Meet link, and holidays. All mutations are
admin-only; serialization keeps the wire shape in `services/course_serializers`.
"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from kflow_api.plugins.dependencies import get_db, require_admin
from kflow_api.schemas.course_inputs import (
    BatchCreateRequest,
    BatchPatchRequest,
    CourseHolidayInput,
)
from kflow_api.schemas.course_outputs import BatchResponse
from kflow_api.services import courses as course_service
from kflow_api.services.activity import actor_from_user
from kflow_api.services.auth import AuthenticatedUser
from kflow_api.services.course_serializers import batch_out

router = APIRouter(tags=["courses"])


@router.post(
    "/courses/{course_id}/batches",
    response_model=BatchResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_batch(
    course_id: str,
    payload: BatchCreateRequest,
    actor: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> BatchResponse:
    """Add a new cohort/time-slot to an existing course."""
    course_service.course_or_404(db, course_id)
    return BatchResponse(batch=batch_out(course_service.add_batch(db, course_id, payload, actor=actor_from_user(actor))))


@router.patch("/courses/{course_id}/batches/{batch_id}", response_model=BatchResponse)
def patch_batch(
    course_id: str,
    batch_id: str,
    payload: BatchPatchRequest,
    actor: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> BatchResponse:
    """Update name, capacity, mentor, status, or the whole schedule."""
    batch = course_service.batch_or_404(db, course_id, batch_id)
    return BatchResponse(batch=batch_out(course_service.patch_batch(db, batch, payload, actor=actor_from_user(actor))))


@router.post(
    "/courses/{course_id}/batches/{batch_id}/holidays",
    response_model=BatchResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_holiday(
    course_id: str,
    batch_id: str,
    payload: CourseHolidayInput,
    actor: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> BatchResponse:
    """Add an explicit leave date on top of the weekly off days."""
    batch = course_service.batch_or_404(db, course_id, batch_id)
    return BatchResponse(batch=batch_out(course_service.add_holiday(db, batch, payload, actor=actor_from_user(actor))))


@router.delete("/courses/{course_id}/batches/{batch_id}/holidays/{day}", response_model=BatchResponse)
def remove_holiday(
    course_id: str,
    batch_id: str,
    day: date,
    actor: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> BatchResponse:
    """Remove one leave date; the path date is `YYYY-MM-DD`."""
    batch = course_service.batch_or_404(db, course_id, batch_id)
    return BatchResponse(batch=batch_out(course_service.remove_holiday(db, batch, day.isoformat(), actor=actor_from_user(actor))))
