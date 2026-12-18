from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from kflow_api.plugins.dependencies import get_db, require_admin
from kflow_api.plugins.errors import ApiError
from kflow_api.schemas.admin import LogoUploadResponse
from kflow_api.schemas.auth import OkResponse
from kflow_api.services.activity import actor_from_user
from kflow_api.services.auth import AuthenticatedUser
from kflow_api.services.branding import LOGO_URL, clear_logo, save_logo
from kflow_api.services.settings import get_workspace_settings

router = APIRouter()

# Early reject before reading the body when the client declares the size.
MAX_DECLARED_BYTES = 300 * 1024


@router.put("/branding/logo", response_model=LogoUploadResponse)
async def upload_logo(
    request: Request,
    user: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> LogoUploadResponse:
    """Raw-body upload: the request body IS the image, content-type says which.

    Avoids a multipart dependency and keeps the endpoint trivially testable.
    The admin check runs before the body is read (dependency ordering).
    """
    declared = request.headers.get("content-length")
    if declared and not declared.isdigit():
        raise ApiError(400, "VALIDATION_ERROR", "Invalid content-length")
    if declared and int(declared) > MAX_DECLARED_BYTES:
        raise ApiError(400, "VALIDATION_ERROR", "Logo must be 256 KB or smaller")

    body = await request.body()
    mime = (request.headers.get("content-type") or "").split(";")[0].strip().lower()
    if not mime:
        raise ApiError(400, "VALIDATION_ERROR", "Send the image with an explicit content-type")

    ws = get_workspace_settings(db, request.app.state.settings)
    await run_in_threadpool(save_logo, db, ws, content=body, mime=mime, actor=actor_from_user(user))
    return LogoUploadResponse(logoUrl=LOGO_URL, updatedAt=ws.logo_updated_at)  # type: ignore[arg-type]


@router.delete("/branding/logo", response_model=OkResponse)
def delete_logo(
    request: Request,
    user: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> OkResponse:
    ws = get_workspace_settings(db, request.app.state.settings)
    clear_logo(db, ws, actor=actor_from_user(user))
    return OkResponse()
