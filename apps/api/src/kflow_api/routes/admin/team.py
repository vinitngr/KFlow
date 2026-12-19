from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from kflow_api.config import Settings
from kflow_api.plugins.auth import get_current_user
from kflow_api.plugins.dependencies import get_db, get_settings, require_admin
from kflow_api.plugins.errors import ApiError
from kflow_api.schemas.team import (
    TeamInviteRequest,
    TeamInviteResponse,
    TeamListResponse,
    TeamPatchRequest,
    TeamPatchResponse,
    TeamRemoveResponse,
    TeamResendResponse,
)
from kflow_api.services.auth import AuthenticatedUser, get_user_by_id
from kflow_api.services.email_delivery import build_sender
from kflow_api.services.settings import get_workspace_settings
from kflow_api.services.team import (
    get_or_create_profile,
    invite_member,
    list_team,
    member_out,
    patch_member,
    remove_member,
    resend_invite,
    workspace_tags,
)
from kflow_api.services.workload import open_load_by_user
from kflow_email import EmailConfigError, EmailSendError, invite_email

router = APIRouter()


def _get_member_or_404(db: Session, user_id: str) -> object:
    user = get_user_by_id(db, user_id)
    if user is None:
        raise ApiError(404, "NOT_FOUND", "No such team member")
    return user


@router.get("/team", response_model=TeamListResponse)
def list_members(
    viewer: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
    config: Settings = Depends(get_settings),
) -> TeamListResponse:
    """Every signed-in user may view the team; only admins may change it."""
    load = open_load_by_user(db)
    return TeamListResponse(
        members=[member_out(db, user, profile, load.get(user.id, 0)) for user, profile in list_team(db)],
        tags=sorted(workspace_tags(db, config), key=str.lower),
        viewerRole=viewer.role,
    )


@router.post("/team", response_model=TeamInviteResponse)
async def invite(
    payload: TeamInviteRequest,
    actor: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
    config: Settings = Depends(get_settings),
) -> TeamInviteResponse:
    """Invite a member: create the pending user and send the setup email.

    A failed email does not fail the invite — the pending member exists and
    the admin can fix delivery settings and resend."""
    ws = get_workspace_settings(db, config)
    user, profile, setup_url = invite_member(
        db,
        payload,
        actor=actor,
        settings=config,
        known_tags=workspace_tags(db, config),
    )

    email_sent = False
    detail = ""
    try:
        sender, _ = build_sender(db, config)
        result = await sender.send(
            invite_email(
                to=user.email,
                workspace_name=ws.workspace_name,
                inviter_name=actor.name,
                setup_url=setup_url,
            )
        )
        email_sent, detail = result.delivered, result.detail
    except EmailConfigError as exc:
        detail = str(exc)
    except EmailSendError as exc:
        detail = str(exc)

    return TeamInviteResponse(
        member=member_out(db, user, profile, 0),
        setupUrl=setup_url if config.can_expose_password_links else None,
        emailSent=email_sent,
        emailDetail=detail,
    )


@router.patch("/team/{user_id}", response_model=TeamPatchResponse)
def patch(
    user_id: str,
    payload: TeamPatchRequest,
    actor: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
    config: Settings = Depends(get_settings),
) -> TeamPatchResponse:
    """Admins manage members; every user may patch their own availability.
    The service enforces which fields each caller may touch."""
    user = _get_member_or_404(db, user_id)
    profile = patch_member(db, user, payload, actor=actor, known_tags=workspace_tags(db, config))
    return TeamPatchResponse(member=member_out(db, user, profile, open_load_by_user(db).get(user.id, 0)))


@router.delete("/team/{user_id}", response_model=TeamRemoveResponse)
def remove(
    user_id: str,
    actor: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> TeamRemoveResponse:
    user = _get_member_or_404(db, user_id)
    email = remove_member(db, user, actor=actor)
    return TeamRemoveResponse(removedEmail=email)


@router.post("/team/{user_id}/resend-invite", response_model=TeamResendResponse)
async def resend(
    user_id: str,
    actor: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
    config: Settings = Depends(get_settings),
) -> TeamResendResponse:
    user = _get_member_or_404(db, user_id)
    token = resend_invite(db, user, actor=actor, settings=config)
    ws = get_workspace_settings(db, config)
    setup_url = f"{config.public_url.rstrip('/')}/setup-password?token={token}"

    email_sent = False
    detail = ""
    try:
        sender, _ = build_sender(db, config)
        result = await sender.send(
            invite_email(
                to=user.email,
                workspace_name=ws.workspace_name,
                inviter_name=actor.name,
                setup_url=setup_url,
            )
        )
        email_sent, detail = result.delivered, result.detail
    except EmailConfigError as exc:
        detail = str(exc)
    except EmailSendError as exc:
        detail = str(exc)

    return TeamResendResponse(
        emailSent=email_sent,
        emailDetail=detail,
        setupUrl=setup_url if config.can_expose_password_links else None,
    )
