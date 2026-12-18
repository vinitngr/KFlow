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

def set_banner(
    db: Session,
    course: Course,
    data: bytes,
    content_type: str,
    *,
    actor: ActorRef | None = None,
) -> Course:
    """Store banner bytes on the course; the public URL is derived from the id."""
    if course.banner_data == data and course.banner_mime == content_type:
        return course
    had_banner = course.banner_data is not None
    course.banner_data = data
    course.banner_mime = content_type
    course.banner_url = f"/api/courses/{course.id}/banner"
    record_activity(
        db,
        type="course.updated",
        summary=f'Course "{course.title}" banner updated',
        actor=actor,
        subject_type="course",
        subject_id=course.id,
        subject_label=course.title,
        meta={
            "changedFields": ["banner"],
            "changes": {
                "banner": {
                    "from": "present" if had_banner else None,
                    "to": content_type,
                }
            },
        },
    )
    db.commit()
    db.refresh(course)
    return course



def clear_banner(
    db: Session, course: Course, *, actor: ActorRef | None = None
) -> Course:
    """Remove a banner; clearing an already-empty banner is a no-op."""
    if course.banner_data is not None or course.banner_url is not None or course.banner_mime is not None:
        previous_mime = course.banner_mime
        course.banner_data = None
        course.banner_mime = None
        course.banner_url = None
        record_activity(
            db,
            type="course.updated",
            summary=f'Course "{course.title}" banner removed',
            actor=actor,
            subject_type="course",
            subject_id=course.id,
            subject_label=course.title,
            meta={
                "changedFields": ["banner"],
                "changes": {"banner": {"from": previous_mime, "to": None}},
            },
        )
        db.commit()
        db.refresh(course)
    return course



def delete_course(
    db: Session, course: Course, *, config=None, actor: ActorRef | None = None
) -> str:
    """Delete a course and everything that hangs off it.

    Batches, syllabus, assets, demo joiners, enrollments and their attendance
    cascade with the row. Contacts survive: a person is workspace data, not
    course data, and may be enrolled elsewhere."""
    from kflow_api.services import tags

    course_id = course.id
    course_title = course.title
    previous_status = course.status
    batch_count = len(course.batches or [])
    rows = list(
        db.execute(
            select(Enrollment.id, Enrollment.contact_id).where(
                Enrollment.course_id == course_id
            )
        ).all()
    )
    order_rows = list(
        db.execute(
            select(Order.id, Order.contact_id).where(Order.course_id == course_id)
        ).all()
    )
    for enrollment_id, _contact_id in rows:
        tags.remove_assignment(db, source_type="enrollment", source_id=enrollment_id)
    for order_id, _contact_id in order_rows:
        tags.remove_assignment(db, source_type="order", source_id=order_id)
    course_tag = tags.enrollment_tag_for_course(db, course_id)
    unpaid_tag = tags.unpaid_tag_for_course(db, course_id)
    batch_tags = [
        tag
        for batch in course.batches
        if (tag := tags.enrollment_batch_tag_for_batch(db, batch.id)) is not None
    ]
    tag_ids = list(
        dict.fromkeys(
            [tag.id for tag in ([course_tag] if course_tag is not None else []) + ([unpaid_tag] if unpaid_tag is not None else []) + batch_tags]
        )
    )
    contact_ids = list(
        dict.fromkeys(
            [contact_id for _, contact_id in rows]
            + [contact_id for _, contact_id in order_rows]
        )
    )
    from kflow_api.services import demand as demand_service

    demand_service.unlink_demand_from_course(db, course)
    db.delete(course)
    record_activity(
        db,
        type="course.deleted",
        summary=f'Course "{course_title}" deleted',
        actor=actor,
        subject_type="course",
        subject_id=course_id,
        subject_label=course_title,
        meta={
            "status": previous_status,
            "batchCount": batch_count,
            "enrollmentCount": len(rows),
            "orderCount": len(order_rows),
        },
    )
    db.commit()
    from kflow_api.services.tag_sync import delete_tag, push_contact_tags

    if config is not None:
        for contact_id in contact_ids:
            push_contact_tags(db, config, contact_id)
    # Push first while the tags are still mapped so contact PATCHes can strip
    # them, then remove the now-orphaned course/batch tags (and Kipps mirrors).
    for tag_id in tag_ids:
        delete_tag(db, config, tag_id=tag_id)
    return course_id



