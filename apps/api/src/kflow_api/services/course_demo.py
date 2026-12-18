"""Demo class policy and joiner lifecycle.

Demo joiners are prospects, not enrollments. The course stores the policy
(enabled, per-learner cap, capacity, Meet link); decisions move one joiner
through pending → approved / waitlisted / rejected. No Kipps calls here.
"""

from __future__ import annotations

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from kflow_db import Course, DemoJoiner, utcnow

from kflow_api.plugins.errors import ApiError
from kflow_api.schemas.course_inputs import (
    DemoDecisionRequest,
    DemoJoinerCreateRequest,
    DemoPatchRequest,
)
from kflow_api.services.courses import batch_or_404


def lock_demo_course(db: Session, course_id: str) -> None:
    """Serialize capacity decisions on SQLite as well as row-locking databases."""
    db.execute(update(Course).where(Course.id == course_id).values(
        demo_enabled=Course.demo_enabled, updated_at=Course.updated_at,
    ))


def list_joiners(db: Session, course_id: str) -> list[DemoJoiner]:
    return list(
        db.scalars(
            select(DemoJoiner)
            .where(DemoJoiner.course_id == course_id)
            .order_by(DemoJoiner.requested_at.desc(), DemoJoiner.id)
        )
    )


def joiner_or_404(db: Session, course_id: str, joiner_id: str) -> DemoJoiner:
    joiner = db.get(DemoJoiner, joiner_id)
    if joiner is None or joiner.course_id != course_id:
        raise ApiError(404, "NOT_FOUND", f"No demo joiner {joiner_id} on course {course_id}")
    return joiner


def patch_demo(db: Session, course: Course, payload: DemoPatchRequest) -> Course:
    """Partial policy update; only fields present in the body change."""
    sent = payload.model_fields_set
    if payload.enabled is not None:
        course.demo_enabled = payload.enabled
    if payload.maxPerLearner is not None:
        course.demo_max_per_learner = payload.maxPerLearner
    if payload.capacity is not None:
        course.demo_capacity = payload.capacity
    if "meetUrl" in sent:
        course.demo_meet_url = payload.meetUrl
    if "nextSession" in sent:
        course.demo_next_session = payload.nextSession
    db.commit()
    db.refresh(course)
    return course


def register_joiner(
    db: Session, course: Course, payload: DemoJoinerCreateRequest
) -> DemoJoiner:
    if not course.demo_enabled:
        raise ApiError(409, "CONFLICT", "Demo classes are disabled for this course")
    if payload.preferredBatchId:
        batch_or_404(db, course.id, payload.preferredBatchId)

    joiner = DemoJoiner(
        course_id=course.id,
        name=payload.name.strip(),
        phone=payload.phone.strip(),
        email=str(payload.email) if payload.email else None,
        source=payload.source,
        note=payload.note,
        assigned_seat=payload.assignedSeat,
        preferred_batch_id=payload.preferredBatchId,
        status="pending",
        history=[],
    )
    db.add(joiner)
    db.commit()
    db.refresh(joiner)
    return joiner


def _history(joiner: DemoJoiner) -> list[dict]:
    return [item for item in (joiner.history or []) if isinstance(item, dict)]


def decide_joiner(
    db: Session,
    course: Course,
    joiner: DemoJoiner,
    payload: DemoDecisionRequest,
) -> DemoJoiner:
    lock_demo_course(db, course.id)
    db.refresh(course)
    db.refresh(joiner)
    if payload.batchId:
        batch_or_404(db, course.id, payload.batchId)
        joiner.preferred_batch_id = payload.batchId

    if payload.action == "approve":
        # Capacity 0 means "no demo cap configured".
        if course.demo_capacity:
            approved = db.scalar(
                select(func.count())
                .select_from(DemoJoiner)
                .where(
                    DemoJoiner.course_id == course.id,
                    DemoJoiner.id != joiner.id,
                    DemoJoiner.status.in_(("approved", "pending")),
                )
            )
            if joiner.status != "approved" and (approved or 0) >= course.demo_capacity:
                raise ApiError(409, "CONFLICT", "The demo class is full")
        joiner.status = "approved"
    elif payload.action == "waitlist":
        joiner.status = "waitlisted"
    elif payload.action == "reject":
        joiner.status = "rejected"
    elif payload.action == "mark_attended":
        history = _history(joiner)
        today = utcnow().date().isoformat()
        cap = course.demo_max_per_learner
        # The cap gates repeat demo classes until an admin approves the joiner.
        if cap and len(history) >= cap and joiner.status != "approved":
            raise ApiError(
                409,
                "CONFLICT",
                f"{joiner.name} has used the {cap}-class demo allowance — approve them to allow another",
            )
        if not any(item.get("date") == today for item in history):
            history.append({"date": today, "attended": True})
            joiner.history = history

    db.commit()
    db.refresh(joiner)
    return joiner
