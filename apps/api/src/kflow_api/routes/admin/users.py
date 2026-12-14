from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from kflow_api.config import Settings
from kflow_api.plugins.auth import get_current_user
from kflow_api.plugins.dependencies import get_db, get_settings
from kflow_api.plugins.errors import ApiError
from kflow_api.schemas.admin import InviteUserRequest, InviteUserResponse
from kflow_api.schemas.auth import UserOut
from kflow_api.services.auth import (
    AuthenticatedUser,
    create_password_token,
    create_user,
    get_user_by_email,
)

router = APIRouter()


@router.post("/users", response_model=InviteUserResponse)
def invite_user(
    payload: InviteUserRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> InviteUserResponse:
    if current_user.role.lower() != "admin":
        raise ApiError(403, "FORBIDDEN", "Only an admin can invite teammates")
    if get_user_by_email(db, payload.email) is not None:
        raise ApiError(409, "CONFLICT", "A user with that email already exists")

    user = create_user(
        db,
        email=payload.email,
        name=payload.name,
        role=payload.role,
    )
    token = create_password_token(
        db,
        user,
        purpose="setup",
        ttl_minutes=settings.password_token_ttl_minutes,
    )
    setup_url = None
    if settings.can_expose_password_links:
        setup_url = f"{settings.public_url.rstrip('/')}/setup-password?token={token}"

    return InviteUserResponse(
        user=UserOut(
            id=user.id,
            email=user.email,
            name=user.name,
            role=user.role,
            hue=user.hue,
        ),
        setupUrl=setup_url,
    )
