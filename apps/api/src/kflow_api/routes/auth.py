from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from kflow_api.config import Settings
from kflow_api.plugins.auth import get_current_user
from kflow_api.plugins.dependencies import get_db, get_settings
from kflow_api.plugins.errors import ApiError
from kflow_api.schemas.auth import (
    AuthResponse,
    ClaimOwnerRequest,
    ClaimOwnerStatusResponse,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    LoginRequest,
    OkResponse,
    PasswordTokenRequest,
    UserOut,
    WorkspaceOut,
)
from kflow_api.services.auth import (
    AuthenticatedUser,
    authenticate,
    consume_password_token,
    create_password_token,
    create_session,
    get_user_by_email,
    get_user_by_id,
    last_login_at,
    revoke_session,
    revoke_user_sessions,
    set_password,
)
from kflow_api.services.branding import LOGO_URL, has_logo
from kflow_api.services.settings import get_workspace_settings
from kflow_api.services.team import claim_workspace, get_or_create_profile, pending_claim_token
from kflow_db import TeamProfile

router = APIRouter()


def _user_out(user: AuthenticatedUser) -> UserOut:
    return UserOut(
        id=user.id,
        email=user.email,
        name=user.name,
        role=user.role,
        hue=user.hue,
    )


def _workspace_out(db: Session, config: Settings) -> WorkspaceOut:
    ws = get_workspace_settings(db, config)
    return WorkspaceOut(
        name=ws.workspace_name,
        logoUrl=LOGO_URL if has_logo(ws) else None,
    )


@router.post("/login", response_model=AuthResponse)
def login(
    payload: LoginRequest,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthResponse:
    user = authenticate(db, payload.email, payload.password)
    if user is None:
        raise ApiError(401, "UNAUTHORIZED", "Invalid email or password")

    raw_token = create_session(db, user, ttl_hours=settings.session_ttl_hours)
    response.set_cookie(
        key=settings.session_cookie_name,
        value=raw_token,
        httponly=True,
        secure=settings.secure_cookie,
        samesite="lax",
        max_age=settings.session_ttl_hours * 3600,
        path="/",
    )
    return AuthResponse(user=_user_out(user), workspace=_workspace_out(db, settings))


@router.post("/logout", response_model=OkResponse)
def logout(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> OkResponse:
    revoke_session(db, request.cookies.get(settings.session_cookie_name))
    response.delete_cookie(
        key=settings.session_cookie_name,
        path="/",
        secure=settings.secure_cookie,
        httponly=True,
        samesite="lax",
    )
    return OkResponse()


@router.get("/me", response_model=AuthResponse)
def me(
    user: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthResponse:
    profile = get_or_create_profile(db, get_user_by_id(db, user.id))
    return AuthResponse(
        user=UserOut(
            id=user.id,
            email=user.email,
            name=user.name,
            role=user.role,
            hue=user.hue,
            isActive=True,
            available=profile.available,
            createdAt=user.created_at,
            updatedAt=user.updated_at,
            lastLoginAt=last_login_at(db, user.id),
        ),
        workspace=_workspace_out(db, settings),
    )


@router.post("/forgot-password", response_model=ForgotPasswordResponse)
def forgot_password(
    payload: ForgotPasswordRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ForgotPasswordResponse:
    user = get_user_by_email(db, payload.email)
    reset_url: str | None = None
    if user is not None and user.is_active:
        raw_token = create_password_token(
            db,
            user,
            purpose="reset",
            ttl_minutes=settings.password_token_ttl_minutes,
        )
        if settings.can_expose_password_links:
            reset_url = f"{settings.public_url.rstrip('/')}/reset-password?token={raw_token}"
    return ForgotPasswordResponse(resetUrl=reset_url)


@router.post("/reset-password", response_model=OkResponse)
def reset_password(
    payload: PasswordTokenRequest,
    db: Session = Depends(get_db),
) -> OkResponse:
    user = consume_password_token(db, payload.token, purpose="reset")
    if user is None or not user.is_active:
        raise ApiError(400, "BAD_REQUEST", "This reset link is invalid or has expired")
    set_password(db, user, payload.password)
    revoke_user_sessions(db, user.id)
    return OkResponse()


@router.post("/setup-password", response_model=OkResponse)
def setup_password(
    payload: PasswordTokenRequest,
    db: Session = Depends(get_db),
) -> OkResponse:
    user = consume_password_token(db, payload.token, purpose="setup")
    if user is None or not user.is_active:
        raise ApiError(400, "BAD_REQUEST", "This setup link is invalid or has expired")
    set_password(db, user, payload.password)
    revoke_user_sessions(db, user.id)
    # The invite is complete: pending -> active (disabled stays disabled).
    profile = get_or_create_profile(db, user)
    if profile.status == TeamProfile.STATUS_PENDING:
        profile.status = TeamProfile.STATUS_ACTIVE
        db.commit()
    return OkResponse()


@router.get("/claim-owner", response_model=ClaimOwnerStatusResponse)
def claim_owner_status(token: str, db: Session = Depends(get_db)) -> ClaimOwnerStatusResponse:
    """Does this first-run claim link still work? (The page checks before
    showing the form.)"""
    return ClaimOwnerStatusResponse(valid=pending_claim_token(db, token))


@router.post("/claim-owner", response_model=AuthResponse)
def claim_owner(
    payload: ClaimOwnerRequest,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthResponse:
    """First run: the person with the printed setup link becomes the Owner.

    The token is single-use and deleted on success; later restarts with the
    same database never print it again."""
    user = claim_workspace(db, payload.token, email=payload.email, name=payload.name, password=payload.password)
    raw_token = create_session(db, user, ttl_hours=settings.session_ttl_hours)
    response.set_cookie(
        key=settings.session_cookie_name,
        value=raw_token,
        httponly=True,
        secure=settings.secure_cookie,
        samesite="lax",
        max_age=settings.session_ttl_hours * 3600,
        path="/",
    )
    return AuthResponse(
        user=UserOut(
            id=user.id,
            email=user.email,
            name=user.name,
            role=user.role,
            hue=user.hue,
        ),
        workspace=_workspace_out(db, settings),
    )
