from __future__ import annotations

import hashlib

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from kflow_api.plugins.dependencies import get_db
from kflow_api.plugins.errors import ApiError
from kflow_api.services import courses as course_service
from kflow_api.services.branding import has_logo
from kflow_api.services.settings import get_workspace_settings

router = APIRouter()

# Uploaded SVGs must never execute scripts when opened directly. A strict CSP
# plus nosniff keeps inline scripts and MIME confusion out of the picture.
LOGO_HEADERS = {
    "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'",
    "X-Content-Type-Options": "nosniff",
    "Cache-Control": "public, max-age=60",
}


@router.get("/branding/logo", include_in_schema=True)
def get_logo(request: Request, db: Session = Depends(get_db)) -> Response:
    """Public: the logo shows on the login page and as a favicon candidate."""
    ws = get_workspace_settings(db, request.app.state.settings)
    if not has_logo(ws):
        raise ApiError(404, "NOT_FOUND", "No logo uploaded yet")

    body = ws.logo_data or b""
    etag = f'"{hashlib.sha256(body).hexdigest()[:32]}"'
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers=LOGO_HEADERS)
    return Response(
        content=body,
        media_type=ws.logo_mime or "application/octet-stream",
        headers={**LOGO_HEADERS, "ETag": etag},
    )


@router.get("/courses/{course_id}/banner", include_in_schema=True)
def get_course_banner(course_id: str, request: Request, db: Session = Depends(get_db)) -> Response:
    """Public: the course banner image, stored like the workspace logo. The
    upload only ever accepts png/jpeg/webp, so CSP can stay strict."""
    course = course_service.course_or_404(db, course_id)
    if not course.banner_data:
        raise ApiError(404, "NOT_FOUND", "No banner uploaded yet")
    etag = f'"{hashlib.sha256(course.banner_data).hexdigest()[:32]}"'
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers=LOGO_HEADERS)
    return Response(
        content=course.banner_data,
        media_type=course.banner_mime or "application/octet-stream",
        headers=LOGO_HEADERS,
    )
