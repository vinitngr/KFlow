from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from kflow_api.config import Settings
from kflow_api.plugins.auth import get_current_user
from kflow_api.plugins.dependencies import get_db, get_settings
from kflow_api.plugins.errors import ApiError
from kflow_api.schemas.auth import (
    AuthResponse,
    ChangePasswordRequest,
    OkResponse,
    RevokeOthersResponse,
    SessionListResponse,
    SessionOut,
    UpdateProfileRequest,
    UserOut,
)
from kflow_api.services.auth import (
    AuthenticatedUser,
    get_session,
    get_user_by_id,
    hash_token,
    list_sessions,
    revoke_other_sessions,
    revoke_session_by_id,
    set_password,
    update_user_name,
    verify_password,
)

router = APIRouter()


def _current_token_hash(request: Request, settings: Settings) -> str | None:
    raw = request.cookies.get(settings.session_cookie_name)
    return hash_token(raw) if raw else None


@router.patch("/me", response_model=AuthResponse)
def update_me(
    payload: UpdateProfileRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AuthResponse:
    """Update the signed-in user's own profile (name only for now)."""
    row = get_user_by_id(db, user.id)
    if row is None:
        raise ApiError(404, "NOT_FOUND", "User no longer exists")
    update_user_name(db, row, payload.name)
    return AuthResponse(
        user=UserOut(
            id=row.id,
            email=row.email,
            name=row.name,
            role=row.role,
            hue=row.hue,
        )
    )


@router.post("/change-password", response_model=OkResponse)
def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    user: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> OkResponse:
    """Change the current password. Other sessions are revoked so a stolen
    cookie does not survive a password change."""
    row = get_user_by_id(db, user.id)
    if row is None:
        raise ApiError(404, "NOT_FOUND", "User no longer exists")
    if not verify_password(payload.currentPassword, row.password_hash):
        raise ApiError(401, "UNAUTHORIZED", "Current password is incorrect")
    set_password(db, row, payload.newPassword)
    revoke_other_sessions(db, row.id, keep_token_hash=_current_token_hash(request, settings))
    return OkResponse()


@router.get("/sessions", response_model=SessionListResponse)
def list_my_sessions(
    request: Request,
    user: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SessionListResponse:
    current_hash = _current_token_hash(request, settings)
    sessions = [
        SessionOut(
            id=session.id,
            createdAt=session.created_at,
            expiresAt=session.expires_at,
            current=session.token_hash == current_hash,
        )
        for session in list_sessions(db, user.id)
    ]
    return SessionListResponse(sessions=sessions)


@router.delete("/sessions/{session_id}", response_model=OkResponse)
def revoke_my_session(
    session_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OkResponse:
    session = get_session(db, user.id, session_id)
    if session is None:
        raise ApiError(404, "NOT_FOUND", "Unknown session")
    revoke_session_by_id(db, session)
    return OkResponse()


@router.post("/sessions/revoke-others", response_model=RevokeOthersResponse)
def revoke_my_other_sessions(
    request: Request,
    user: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> RevokeOthersResponse:
    revoked = revoke_other_sessions(db, user.id, keep_token_hash=_current_token_hash(request, settings))
    return RevokeOthersResponse(revoked=revoked)
