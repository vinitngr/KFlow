"""Syllabus and course asset mutations.

Syllabus order is maintained here: appends go to the end, deletes reindex the
remaining modules so the agent always sees 0…n. Assets are metadata only for
now — no chunking or embedding pipeline yet.
"""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from kflow_db import CourseAsset, CourseSyllabus

from kflow_api.plugins.errors import ApiError
from kflow_api.schemas.course_inputs import AssetRequest, SyllabusModuleRequest


def list_syllabus(db: Session, course_id: str) -> list[CourseSyllabus]:
    return list(
        db.scalars(
            select(CourseSyllabus)
            .where(CourseSyllabus.course_id == course_id)
            .order_by(CourseSyllabus.order, CourseSyllabus.created_at)
        )
    )


def append_module(
    db: Session, course_id: str, payload: SyllabusModuleRequest
) -> list[CourseSyllabus]:
    highest = db.scalar(
        select(func.max(CourseSyllabus.order)).where(CourseSyllabus.course_id == course_id)
    )
    db.add(
        CourseSyllabus(
            course_id=course_id,
            order=(highest if highest is not None else -1) + 1,
            title=payload.title.strip(),
            summary=payload.summary,
            topics=list(payload.topics),
            sessions=payload.sessions,
            status=payload.status,
        )
    )
    db.commit()
    return list_syllabus(db, course_id)


def delete_module(db: Session, course_id: str, module_id: str) -> list[CourseSyllabus]:
    module = db.get(CourseSyllabus, module_id)
    if module is None or module.course_id != course_id:
        raise ApiError(404, "NOT_FOUND", f"No syllabus module {module_id} on course {course_id}")
    db.delete(module)
    db.flush()
    for index, remaining in enumerate(list_syllabus(db, course_id)):
        remaining.order = index
    db.commit()
    return list_syllabus(db, course_id)


def add_asset(db: Session, course_id: str, payload: AssetRequest) -> CourseAsset:
    asset = CourseAsset(
        course_id=course_id,
        name=payload.name.strip(),
        kind=payload.kind.strip(),
        description=payload.description,
        size=payload.size,
        url=payload.url,
        # Empty until the knowledge base attaches chunk metadata.
        extra={},
    )
    db.add(asset)
    db.commit()
    db.refresh(asset)
    return asset


def asset_or_404(db: Session, course_id: str, asset_id: str) -> CourseAsset:
    asset = db.get(CourseAsset, asset_id)
    if asset is None or asset.course_id != course_id:
        raise ApiError(404, "NOT_FOUND", f"No asset {asset_id} on course {course_id}")
    return asset


def delete_asset(db: Session, asset: CourseAsset) -> str:
    asset_id = asset.id
    db.delete(asset)
    db.commit()
    return asset_id
