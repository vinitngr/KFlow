"""Course aggregate writes; existing callers retain the course service interface."""
from __future__ import annotations
import re
from sqlalchemy import select
from sqlalchemy.orm import Session
from kflow_db import Course, CourseAsset, CourseBatch, CourseSyllabus, Enrollment, Order
from kflow_db.base import utcnow
from kflow_api.plugins.errors import ApiError
from kflow_api.schemas.course_inputs import (
    BatchPatchRequest, CourseBatchInput, CourseCreateRequest, CourseDemoInput,
    CourseHolidayInput, CoursePatchRequest, CourseScheduleInput,
)
from kflow_api.services.activity import ActorRef, record_activity

from .course_helpers import (
    next_batch_id,
    next_course_id,
    list_courses,
    course_or_404,
    batch_or_404,
    apply_demo_input,
    _clean_optional,
)
from .course_batches import add_batch, patch_batch, add_holiday, remove_holiday
from .course_lifecycle import set_banner, clear_banner, delete_course

def create_course(
    db: Session, payload: CourseCreateRequest, *, actor: ActorRef | None = None
) -> Course:
    """Create the course aggregate in one transaction.

    Batches get readable ids in payload order, syllabus modules get 0…n order,
    and demo policy is stored on the course so the agent can quote it."""
    course = Course(
        id=next_course_id(db),
        title=payload.title.strip(),
        category=payload.category.strip(),
        mode=payload.mode.strip(),
        level=payload.level,
        language=payload.language,
        instructor=payload.instructor,
        description=payload.description,
        tags=[tag.strip() for tag in payload.tags if tag.strip()],
        price=payload.price,
        seats=payload.seats,
        duration_weeks=payload.durationWeeks,
        status="Live" if payload.publish else "Draft",
        demand_id=payload.demandId,
    )
    if payload.demo is not None:
        apply_demo_input(course, payload.demo)
    db.add(course)
    db.flush()

    batch_ids: list[str] = []
    for spec in payload.batches:
        batch = add_batch(
            db, course.id, spec, commit=False, emit_event=False
        )
        batch_ids.append(batch.id)
    for index, module in enumerate(payload.syllabus):
        db.add(
            CourseSyllabus(
                course_id=course.id,
                order=index,
                title=module.title.strip(),
                summary=module.summary,
                topics=list(module.topics),
                sessions=module.sessions,
                status=module.status,
            )
        )
    for asset in payload.assets:
        db.add(
            CourseAsset(
                course_id=course.id,
                name=asset.name.strip(),
                kind=asset.kind.strip(),
                description=asset.description,
                size=asset.size,
                url=asset.url,
            )
        )

    from kflow_api.services import demand as demand_service

    demand_service.link_demand_to_course(db, course)
    record_activity(
        db,
        type="course.created",
        summary=f'Course "{course.title}" created',
        actor=actor,
        subject_type="course",
        subject_id=course.id,
        subject_label=course.title,
        meta={
            "status": course.status,
            "price": course.price,
            "seats": course.seats,
            "durationWeeks": course.duration_weeks,
            "tags": list(course.tags or []),
            "batchIds": batch_ids,
            "moduleCount": len(payload.syllabus),
            "assetCount": len(payload.assets),
            "demandId": payload.demandId,
        },
    )
    db.commit()
    db.refresh(course)
    return course



def publish_course(
    db: Session, course: Course, *, actor: ActorRef | None = None
) -> Course:
    """Draft → Live. Publishing twice is a no-op for the course, while the
    linked demand topic is reconciled either way."""
    previous_status = course.status
    if course.status != "Live":
        course.status = "Live"
    from kflow_api.services import demand as demand_service

    demand_service.sync_demand_for_course(db, course)
    if previous_status != "Live":
        record_activity(
            db,
            type="course.published",
            summary=f'Course "{course.title}" published',
            actor=actor,
            subject_type="course",
            subject_id=course.id,
            subject_label=course.title,
            meta={"previousStatus": previous_status, "status": course.status},
        )
    db.commit()
    db.refresh(course)
    return course



def _course_snapshot(course: Course) -> dict[str, object]:
    return {
        "title": course.title,
        "category": course.category,
        "mode": course.mode,
        "level": course.level,
        "language": course.language,
        "instructor": course.instructor,
        "description": course.description,
        "tags": list(course.tags or []),
        "price": course.price,
        "seats": course.seats,
        "durationWeeks": course.duration_weeks,
    }



def patch_course(
    db: Session, course: Course, payload: CoursePatchRequest, *, actor: ActorRef | None = None
) -> Course:
    """Apply only the fields the caller actually sent."""
    before = _course_snapshot(course)
    sent = payload.model_fields_set
    if payload.title is not None:
        course.title = payload.title.strip()
        from kflow_api.services import tags as tag_service

        tag_service.sync_course_tag_name(db, course)
    if payload.category is not None:
        course.category = payload.category.strip()
    if payload.mode is not None:
        course.mode = payload.mode.strip()
    if "level" in sent:
        course.level = _clean_optional(payload.level)
    if "language" in sent:
        course.language = _clean_optional(payload.language)
    if "instructor" in sent:
        course.instructor = _clean_optional(payload.instructor)
    if "description" in sent:
        course.description = _clean_optional(payload.description)
    if payload.tags is not None:
        course.tags = [tag.strip() for tag in payload.tags if tag.strip()]
    if payload.price is not None:
        course.price = payload.price
    if payload.seats is not None:
        course.seats = payload.seats
    if payload.durationWeeks is not None:
        course.duration_weeks = payload.durationWeeks
    after = _course_snapshot(course)
    changed = [field for field in before if before[field] != after[field]]
    if changed:
        record_activity(
            db,
            type="course.updated",
            summary=f'Course "{course.title}" updated: {", ".join(changed)}',
            actor=actor,
            subject_type="course",
            subject_id=course.id,
            subject_label=course.title,
            meta={
                "changedFields": changed,
                "changes": {
                    field: {"from": before[field], "to": after[field]} for field in changed
                },
            },
        )
    db.commit()
    db.refresh(course)
    return course
