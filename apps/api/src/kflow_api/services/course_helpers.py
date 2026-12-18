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

_COURSE_ID_RE = re.compile(r"^CRS-(\d+)$")
_BATCH_SUFFIX_RE = re.compile(r"-B(\d+)$")

def next_course_id(db: Session) -> str:
    """`CRS-01`, `CRS-02`, … — readable ids the dashboard and agent share."""
    highest = 0
    for value in db.scalars(select(Course.id)):
        match = _COURSE_ID_RE.match(value)
        if match:
            highest = max(highest, int(match.group(1)))
    return f"CRS-{highest + 1:02d}"



def next_batch_id(db: Session, course_id: str) -> str:
    """`<courseId>-B1`, `-B2`, … scoped to one course."""
    highest = 0
    for value in db.scalars(select(CourseBatch.id).where(CourseBatch.course_id == course_id)):
        match = _BATCH_SUFFIX_RE.search(value)
        if match:
            highest = max(highest, int(match.group(1)))
    return f"{course_id}-B{highest + 1}"



def list_courses(db: Session) -> list[Course]:
    return list(db.scalars(select(Course).order_by(Course.created_at.desc(), Course.id)))



def course_or_404(db: Session, course_id: str) -> Course:
    course = db.get(Course, course_id)
    if course is None:
        raise ApiError(404, "NOT_FOUND", f"No course with id {course_id}")
    return course



def batch_or_404(db: Session, course_id: str, batch_id: str) -> CourseBatch:
    batch = db.get(CourseBatch, batch_id)
    if batch is None or batch.course_id != course_id:
        raise ApiError(404, "NOT_FOUND", f"No batch {batch_id} on course {course_id}")
    return batch



def apply_schedule(batch: CourseBatch, schedule: CourseScheduleInput) -> None:
    batch.start_date = schedule.startDate
    batch.end_date = schedule.endDate
    batch.days = list(schedule.days)
    batch.start_time = schedule.startTime
    batch.duration_minutes = schedule.durationMinutes
    batch.timezone = schedule.timezone
    batch.meet_url = schedule.meetUrl
    batch.holidays = [
        {"date": holiday.date.isoformat(), "label": holiday.label}
        for holiday in schedule.holidays
    ]



def apply_demo_input(course: Course, demo: CourseDemoInput) -> None:
    course.demo_enabled = demo.enabled
    course.demo_max_per_learner = demo.maxPerLearner
    course.demo_capacity = demo.capacity
    course.demo_meet_url = demo.meetUrl
    course.demo_next_session = demo.nextSession



def _clean_optional(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None



