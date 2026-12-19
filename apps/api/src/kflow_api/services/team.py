from __future__ import annotations

from kflow_api.services.activity import actor_from_user, record_activity

import hashlib
import secrets

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from kflow_db import BootstrapState, TeamProfile, User, utcnow

from kflow_api.plugins.errors import ApiError
from kflow_api.schemas.team import TeamMemberOut
from kflow_api.services.auth import (
    AuthenticatedUser,
    create_password_token,
    create_user,
    get_user_by_email,
    get_user_by_id,
    last_login_at,
    normalize_email,
    revoke_user_sessions,
)
from kflow_api.services.settings import get_workspace_settings, tags_of

# The permission ladder. Rank order matters everywhere a permission check runs:
# owner > admin > agent > mentor. The owner is the bootstrapped account and
# can never be demoted, disabled, or removed through the API. Agents are
# chat/resolution staff with no admin powers; mentors are the least-privileged
# tier. Any tagged member (either role) can still receive escalations.
ROLE_OWNER = "Owner"
ROLE_ADMIN = "Admin"
ROLE_AGENT = "Agent"
ROLE_MENTOR = "Mentor"

ROLE_RANK: dict[str, int] = {ROLE_MENTOR: 0, ROLE_AGENT: 1, ROLE_ADMIN: 2, ROLE_OWNER: 3}
# Roles an admin may grant. Owner only ever comes from server bootstrap.
ASSIGNABLE_ROLES = (ROLE_ADMIN, ROLE_AGENT, ROLE_MENTOR)

# Avatar colours shared with the dashboard's mock palette.
HUES = ("#0C66E4", "#6E5DC6", "#1F845A", "#B65C02", "#C9372C", "#42526E")

MAX_TAGS = 64


def normalize_role(raw: str) -> str:
    """Map whatever is stored (legacy free text, case variants) onto the ladder.

    Unknown values degrade to Mentor — the least-privileged tier — so a stale
    row can never grant more power than intended. Legacy "Member"/"Manager"
    rows become Mentor too."""
    role = (raw or "").strip().capitalize()
    if role in ROLE_RANK:
        return role
    return ROLE_MENTOR if role in ("Member", "Manager") else ROLE_MENTOR


def can_manage(actor: AuthenticatedUser) -> bool:
    """Owner and admin may manage members; manager and member may not."""
    return normalize_role(actor.role) in (ROLE_OWNER, ROLE_ADMIN)


def hue_for(email: str) -> str:
    digest = hashlib.sha256(email.encode("utf-8")).digest()
    return HUES[digest[0] % len(HUES)]


def get_or_create_profile(db: Session, user: User) -> TeamProfile:
    """Team profile rows are created on invite; this covers users that predate
    the table (e.g. the bootstrapped owner) so reads never need a migration."""
    profile = db.get(TeamProfile, user.id)
    if profile is not None:
        return profile
    profile = TeamProfile(user_id=user.id, status=TeamProfile.STATUS_ACTIVE)
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return profile


def _clean_tags(raw_tags: list[str], known: set[str]) -> list[str]:
    """Strip, dedupe (case-insensitive) and validate against the workspace
    vocabulary. Members may only handle tags the workspace actually has, and
    stored tags always use the vocabulary's exact casing."""
    canonical = {tag.lower(): tag for tag in known}
    cleaned: list[str] = []
    unknown: list[str] = []
    for raw in raw_tags:
        tag = raw.strip()
        if not tag or len(tag) > 60:
            raise ApiError(400, "VALIDATION_ERROR", "Tag names must be 1-60 characters")
        if tag.lower() not in canonical:
            unknown.append(tag)
        elif not any(t.lower() == tag.lower() for t in cleaned):
            cleaned.append(canonical[tag.lower()])
    if unknown:
        raise ApiError(
            400,
            "VALIDATION_ERROR",
            f"Unknown tag(s): {', '.join(sorted(unknown))} — add them to the tags list first",
        )
    return cleaned


def member_out(db: Session, user: User, profile: TeamProfile, open_count: int) -> TeamMemberOut:
    invited_by = get_user_by_id(db, profile.invited_by) if profile.invited_by else None
    return TeamMemberOut(
        id=user.id,
        email=user.email,
        name=user.name,
        role=normalize_role(user.role),
        hue=user.hue or hue_for(user.email),
        status=profile.status,
        tags=list(profile.assigned_tags or []),
        available=profile.available,
        capacity=profile.capacity,
        openAssignments=open_count,
        isActive=user.is_active,
        invitedByName=invited_by.name if invited_by else None,
        invitedAt=profile.invited_at,
        lastLoginAt=last_login_at(db, user.id),
        createdAt=user.created_at,
    )


def list_team(db: Session) -> list[tuple[User, TeamProfile]]:
    """Every member, owner on top, then by rank and name. Pending invitees are
    members too — the dashboard filters them into their own tab."""
    rows: list[tuple[User, TeamProfile]] = []
    for user in db.scalars(select(User)):
        rows.append((user, get_or_create_profile(db, user)))
    rows.sort(key=lambda row: (-ROLE_RANK[normalize_role(row[0].role)], row[0].name.lower()))
    return rows


def invite_member(
    db: Session,
    payload,  # TeamInviteRequest
    *,
    actor: AuthenticatedUser,
    settings,  # Settings
    known_tags: set[str],
) -> tuple[User, TeamProfile, str]:
    """Create a pending user + profile and mint their setup token.

    Returns (user, profile, setup_url) — the URL always goes into the invite
    email; it is only returned over the API in dev (can_expose_password_links).
    """
    if not can_manage(actor):
        raise ApiError(403, "FORBIDDEN", "Only an admin can add team members")
    role = normalize_role(payload.role)
    if role not in ASSIGNABLE_ROLES:
        raise ApiError(400, "VALIDATION_ERROR", f"Role must be one of: {', '.join(ASSIGNABLE_ROLES)}")
    if get_user_by_email(db, payload.email) is not None:
        raise ApiError(409, "CONFLICT", "A user with that email already exists")
    tags = _clean_tags(payload.tags, known_tags)

    user = create_user(
        db, email=payload.email, name=payload.name, role=role, hue=hue_for(normalize_email(payload.email))
    )
    profile = TeamProfile(
        user_id=user.id,
        status=TeamProfile.STATUS_PENDING,
        assigned_tags=tags,
        available=payload.available,
        capacity=payload.capacity,
        invited_by=actor.id,
        invited_at=utcnow(),
    )
    db.add(profile)
    record_activity(db, type="team.invited", summary="Team member invited",
                    actor=actor_from_user(actor), subject_type="team", subject_id=user.id,
                    subject_label=user.name, meta={"role": user.role})
    db.commit()
    db.refresh(profile)

    token = create_password_token(db, user, purpose="setup", ttl_minutes=settings.password_token_ttl_minutes)
    setup_url = f"{settings.public_url.rstrip('/')}/setup-password?token={token}"
    return user, profile, setup_url


def patch_member(
    db: Session,
    target: User,
    payload,  # TeamPatchRequest
    *,
    actor: AuthenticatedUser,
    known_tags: set[str],
) -> TeamProfile:
    """Admin edits, plus one self-service field: availability.

    Admins manage name/role/status/tags/capacity. Any member may mark
    themselves available or away so routing skips them. Availability is a
    routing signal only - sessions and the inbox stay untouched.
    """
    is_admin = can_manage(actor)
    is_self = actor.id == target.id
    if not is_admin and not is_self:
        raise ApiError(403, "FORBIDDEN", "You can only change your own availability")
    if not is_admin:
        if any(
            value is not None
            for value in (payload.name, payload.role, payload.status, payload.tags, payload.capacity)
        ):
            raise ApiError(403, "FORBIDDEN", "Only an admin can change member details")
        if payload.available is None:
            raise ApiError(400, "VALIDATION_ERROR", "Nothing to update")

    profile = get_or_create_profile(db, target)
    before = {"name": target.name, "role": target.role, "status": profile.status,
              "tags": list(profile.assigned_tags or []), "available": profile.available,
              "capacity": profile.capacity}
    if payload.name is not None:
        name = payload.name.strip()
        if not name:
            raise ApiError(400, "VALIDATION_ERROR", "Name cannot be empty")
        target.name = name

    target_role = normalize_role(target.role)
    if target_role == ROLE_OWNER and actor.id != target.id:
        raise ApiError(403, "FORBIDDEN", "The workspace owner cannot be changed by anyone else")
    if payload.role is not None and actor.id == target.id:
        raise ApiError(403, "FORBIDDEN", "You cannot change your own role")
    if payload.role is not None:
        new_role = normalize_role(payload.role)
        if new_role not in ASSIGNABLE_ROLES:
            raise ApiError(400, "VALIDATION_ERROR", f"Role must be one of: {', '.join(ASSIGNABLE_ROLES)}")
        target.role = new_role

    if payload.status is not None:
        if payload.status == "disabled" and actor.id == target.id:
            raise ApiError(400, "VALIDATION_ERROR", "You cannot disable your own account")
        if payload.status == "active" and profile.status == TeamProfile.STATUS_PENDING:
            raise ApiError(
                400,
                "VALIDATION_ERROR",
                "This member hasn't set a password yet — resend the invite instead",
            )
        profile.status = payload.status
        target.is_active = payload.status != TeamProfile.STATUS_DISABLED
        if payload.status == TeamProfile.STATUS_DISABLED:
            # Killing access should end live sessions immediately, not at TTL.
            revoke_user_sessions(db, target.id)

    if payload.tags is not None:
        profile.assigned_tags = _clean_tags(payload.tags, known_tags)

    if payload.available is not None:
        profile.available = payload.available
    if payload.capacity is not None:
        profile.capacity = payload.capacity

    after = {"name": target.name, "role": target.role, "status": profile.status,
             "tags": list(profile.assigned_tags or []), "available": profile.available,
             "capacity": profile.capacity}
    changed = [key for key in before if before[key] != after[key]]
    field_changes = [key for key in changed if key != "available"]
    if field_changes:
        record_activity(db, type="team.member_updated", summary="Team member updated",
                        actor=actor_from_user(actor), subject_type="team", subject_id=target.id,
                        subject_label=target.name, meta={"changedFields": field_changes,
                        "changes": {key: {"from": before[key], "to": after[key]} for key in field_changes}})
    if "available" in changed:
        # Not coalesced: an away/back timeline is the raw material for future
        # workload reporting, and grouping it would erase the transitions.
        record_activity(db, type="team.availability_changed",
                        summary="Marked available for chats" if profile.available else "Marked away from chats",
                        actor=actor_from_user(actor), subject_type="team", subject_id=target.id,
                        subject_label=target.name, meta={"available": profile.available})
    target.updated_at = utcnow()
    profile.updated_at = utcnow()
    db.commit()
    db.refresh(profile)
    return profile


def remove_member(db: Session, target: User, *, actor: AuthenticatedUser) -> str:
    """Delete the member (cascades sessions, tokens, profile). Never the owner."""
    if not can_manage(actor):
        raise ApiError(403, "FORBIDDEN", "Only an admin can remove team members")
    if normalize_role(target.role) == ROLE_OWNER:
        raise ApiError(403, "FORBIDDEN", "The workspace owner cannot be removed")
    if actor.id == target.id:
        raise ApiError(400, "VALIDATION_ERROR", "You cannot remove your own account")
    email = target.email
    record_activity(db, type="team.member_removed", summary="Team member removed",
                    actor=actor_from_user(actor), subject_type="team", subject_id=target.id,
                    subject_label=target.name)
    db.delete(target)
    db.commit()
    return email


def resend_invite(db: Session, target: User, *, actor: AuthenticatedUser, settings) -> str:
    """Fresh setup token for a pending member; the route re-sends the email."""
    if not can_manage(actor):
        raise ApiError(403, "FORBIDDEN", "Only an admin can resend invites")
    profile = get_or_create_profile(db, target)
    if profile.status == TeamProfile.STATUS_DISABLED:
        raise ApiError(400, "VALIDATION_ERROR", "This member is disabled — enable them first")
    if profile.status != TeamProfile.STATUS_PENDING:
        raise ApiError(400, "VALIDATION_ERROR", "This member already has a password — no invite needed")
    return create_password_token(
        db,
        target,
        purpose="setup",
        ttl_minutes=settings.password_token_ttl_minutes,
    )


def workspace_tags(db, settings) -> set[str]:
    """The workspace tag vocabulary, for tag validation and the tag picker."""
    return set(tags_of(get_workspace_settings(db, settings)))


def pending_claim_token(db: Session, token: str) -> bool:
    """Is this the live first-run claim token (timing-safe compare)?"""
    pending = db.get(BootstrapState, 1)
    if pending is None:
        return False
    return secrets.compare_digest(pending.token, token)


def claim_workspace(db: Session, token: str, *, email: str, name: str, password: str) -> User:
    """Rancher-style first run: whoever presents the printed claim token
    creates the workspace Owner. Consumes the token; impossible once an
    Owner exists."""
    if not pending_claim_token(db, token):
        raise ApiError(410, "GONE", "This setup link is not valid")
    has_owner = bool(
        db.scalar(select(func.count()).select_from(User).where(User.role == ROLE_OWNER))
    )
    if has_owner:
        db.delete(db.get(BootstrapState, 1))
        db.commit()
        raise ApiError(410, "GONE", "This workspace has already been claimed")
    if get_user_by_email(db, email) is not None:
        raise ApiError(409, "CONFLICT", "A user with that email already exists")

    user = create_user(
        db,
        email=email,
        name=name,
        role=ROLE_OWNER,
        password=password,
        hue=hue_for(normalize_email(email)),
    )
    db.add(TeamProfile(user_id=user.id, status=TeamProfile.STATUS_ACTIVE))
    db.delete(db.get(BootstrapState, 1))
    db.commit()
    return user
