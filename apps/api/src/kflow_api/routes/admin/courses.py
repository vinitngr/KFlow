"""Course list, create, detail, and publish.

Session-authenticated dashboard routes. Mutations require an admin; every
signed-in member can read. Logic lives in `services/courses.py`.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, UploadFile, status
from sqlalchemy.orm import Session

from kflow_api.config import Settings
from kflow_api.plugins.auth import get_current_user
from kflow_api.plugins.dependencies import get_db, get_settings, require_admin
from kflow_api.plugins.errors import ApiError
from kflow_api.schemas.course_inputs import CourseCreateRequest, CoursePatchRequest
from kflow_api.schemas.course_outputs import (
    CourseDeletedResponse,
    CourseDetailResponse,
    CourseListResponse,
)
from kflow_api.schemas.course_launch import CourseLaunchOut, CourseLaunchRequest, CourseLaunchStatusOut
from kflow_api.services import courses as course_service
from kflow_api.services import course_launch
from kflow_api.services.activity import actor_from_user
from kflow_api.services.auth import AuthenticatedUser
from kflow_api.services.course_serializers import course_detail_out, course_out

router = APIRouter(tags=["courses"])


@router.get("/courses/{course_id}/launch", response_model=CourseLaunchStatusOut)
def get_course_launch(
    course_id: str,
    viewer: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CourseLaunchStatusOut:
    return course_launch.launch_status(db, course_service.course_or_404(db, course_id))


@router.post("/courses/{course_id}/launch", response_model=CourseLaunchOut)
def send_course_launch(
    course_id: str,
    payload: CourseLaunchRequest,
    actor: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
    config: Settings = Depends(get_settings),
) -> CourseLaunchOut:
    return course_launch.send_launch(
        db, course_service.course_or_404(db, course_id), payload.entryIds,
        payload.earlyBirdUntil, payload.idempotencyKey, config,
    )

MAX_BANNER_BYTES = 2 * 1024 * 1024


@router.get("/courses", response_model=CourseListResponse)
def list_courses(
    viewer: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CourseListResponse:
    """Course cards for the dashboard list (no per-learner join)."""
    return CourseListResponse(
        courses=[
            course_out(db, course, include_learners=False)
            for course in course_service.list_courses(db)
        ]
    )


@router.post("/courses", response_model=CourseDetailResponse, status_code=status.HTTP_201_CREATED)
def create_course(
    payload: CourseCreateRequest,
    actor: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> CourseDetailResponse:
    """Create the course aggregate: batches, syllabus, demo policy, assets."""
    return course_detail_out(
        db, course_service.create_course(db, payload, actor=actor_from_user(actor))
    )


@router.get("/courses/{course_id}", response_model=CourseDetailResponse)
def get_course(
    course_id: str,
    viewer: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CourseDetailResponse:
    """Full aggregate: batches, syllabus, files, learners, demo joiners."""
    return course_detail_out(db, course_service.course_or_404(db, course_id))


@router.patch("/courses/{course_id}", response_model=CourseDetailResponse)
def patch_course(
    course_id: str,
    payload: CoursePatchRequest,
    actor: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> CourseDetailResponse:
    """Update course metadata (title, pricing, tags, description, …)."""
    course = course_service.patch_course(
        db,
        course_service.course_or_404(db, course_id),
        payload,
        actor=actor_from_user(actor),
    )
    return course_detail_out(db, course)


@router.post("/courses/{course_id}/publish", response_model=CourseDetailResponse)
def publish_course(
    course_id: str,
    actor: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> CourseDetailResponse:
    """Draft → Live. Publishing an already-live course is a no-op."""
    course = course_service.publish_course(
        db, course_service.course_or_404(db, course_id), actor=actor_from_user(actor)
    )
    return course_detail_out(db, course)


@router.post("/courses/{course_id}/banner", response_model=CourseDetailResponse)
def upload_course_banner(
    course_id: str,
    banner: UploadFile = File(...),
    actor: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> CourseDetailResponse:
    """Store the course banner image (max 2 MB, png/jpeg/webp). The bytes live
    in the DB like the workspace logo; `banner_url` points at the public
    serving route so the dashboard and tools only ever see a URL."""
    allowed = {"image/png", "image/jpeg", "image/webp"}
    content_type = (banner.content_type or "").split(";")[0].strip().lower()
    if content_type not in allowed:
        raise ApiError(415, "UNSUPPORTED_MEDIA_TYPE", "Banner must be a PNG, JPEG or WebP image")
    data = banner.file.read(MAX_BANNER_BYTES + 1)
    if len(data) > MAX_BANNER_BYTES:
        raise ApiError(413, "PAYLOAD_TOO_LARGE", "Banner must be 2 MB or smaller")
    if not data:
        raise ApiError(400, "VALIDATION_ERROR", "The uploaded file is empty")
    course = course_service.course_or_404(db, course_id)
    course = course_service.set_banner(
        db, course, data, content_type, actor=actor_from_user(actor)
    )
    return course_detail_out(db, course)


@router.delete("/courses/{course_id}/banner", response_model=CourseDetailResponse)
def delete_course_banner(
    course_id: str,
    actor: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> CourseDetailResponse:
    """Remove the course banner and clear its public URL."""
    course = course_service.clear_banner(
        db, course_service.course_or_404(db, course_id), actor=actor_from_user(actor)
    )
    return course_detail_out(db, course)


@router.delete("/courses/{course_id}", response_model=CourseDeletedResponse)
def delete_course(
    course_id: str,
    actor: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
    config: Settings = Depends(get_settings),
) -> CourseDeletedResponse:
    """Remove a course and its batches, syllabus, files, joiners, enrollments.

    Contacts are workspace data and are not deleted with the course.
    """
    course = course_service.course_or_404(db, course_id)
    return CourseDeletedResponse(
        removedId=course_service.delete_course(
            db, course, config=config, actor=actor_from_user(actor)
        )
    )
