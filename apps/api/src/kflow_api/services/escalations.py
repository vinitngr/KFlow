"""Human handoff persistence, routing, and email delivery."""

from __future__ import annotations

import logging
from urllib.parse import quote

from kflow_core import normalize_phone
from kflow_core.escalations import Candidate, pick_member
from kflow_db import DEFAULT_ORG_ID, Escalation, MemberNotification, TeamProfile, User, utcnow
from kflow_email import EmailConfigError, EmailSendError, escalation_email
from sqlalchemy import select
from sqlalchemy.orm import Session

from kflow_api.config import Settings
from kflow_api.plugins.errors import ApiError
from kflow_api.schemas.escalations import EscalateInput, EscalateOutput
from kflow_api.services.activity import actor_from_api_key, actor_from_user, record_activity
from kflow_api.services.email_delivery import build_sender
from kflow_api.services.escalation_links import EmailLinkConfigError, escalation_action_urls
from kflow_api.services.notifications import mark_escalation_read
from kflow_api.services.settings import escalation_policy_of, get_workspace_settings
from kflow_api.services.auth import AuthenticatedUser
from kflow_api.services.team import ROLE_ADMIN, ROLE_OWNER, can_manage, normalize_role
from kflow_api.services.tool_payments import tool_phone
from kflow_api.services.workload import open_load_by_user

logger = logging.getLogger("kflow.escalations")


def escalation_policy(db: Session, config: Settings) -> dict[str, bool]:
    values = escalation_policy_of(get_workspace_settings(db, config))
    return {"notifyAssigneeEmail": bool(values["notifyAssigneeEmail"])}


def chat_url(config: Settings, phone: str) -> str:
    template = config.kipps_inbox_url
    if "number" not in template:
        raise ApiError(503, "CONFIG_ERROR", "Kipps inbox URL needs a number placeholder")
    return template.replace("number", quote(phone, safe=""))


def _active_team(db: Session) -> list[tuple[User, TeamProfile]]:
    return list(db.execute(select(User, TeamProfile).join(TeamProfile, TeamProfile.user_id == User.id).where(
        User.is_active.is_(True), TeamProfile.status == TeamProfile.STATUS_ACTIVE,
        TeamProfile.org_id == DEFAULT_ORG_ID,
    )).all())


def _choose(db: Session, team: list[tuple[User, TeamProfile]], tags: list[str]) -> User | None:
    counts = open_load_by_user(db)
    candidates = [Candidate(
        user_id=user.id,
        tags=frozenset(tag.casefold() for tag in (profile.assigned_tags or [])),
        capacity=profile.capacity,
        open_count=counts.get(user.id, 0),
        rating=profile.rating,
        available=profile.available,
    ) for user, profile in team]
    selected = pick_member(candidates, tags)
    return next((user for user, _ in team if user.id == selected), None)


def _notify(db: Session, escalation: Escalation, users: list[User], url: str) -> None:
    for user in users:
        db.add(MemberNotification(
            user_id=user.id, kind="escalation", subject_id=escalation.id,
            title="New learner escalation",
            body=f"{escalation.learner_name or escalation.phone}: {escalation.summary}"[:300],
            target_url=url,
        ))


def _assigned_name(db: Session, escalation: Escalation) -> str | None:
    if not escalation.assigned_user_id:
        return None
    user = db.get(User, escalation.assigned_user_id)
    return user.name if user else None


def _result(escalation: Escalation, assigned_name: str | None = None) -> EscalateOutput:
    if escalation.assigned_user_id:
        who = assigned_name or "a team member"
        msg = f"Escalation {escalation.id} created and assigned to {who}. They'll pick up the chat shortly."
    else:
        msg = f"Escalation {escalation.id} created (unassigned). The admin team was alerted and will follow up shortly."
    return EscalateOutput(
        outcome="assigned" if escalation.assigned_user_id else "unassigned",
        message=msg,
        escalationId=escalation.id,
        status=escalation.status,
        assignedTo=assigned_name,
        phone=escalation.phone,
    )


async def escalate(db: Session, config: Settings, payload: EscalateInput, header_phone: str | None, key) -> EscalateOutput:
    phone = normalize_phone(tool_phone(header_phone, payload.phone))
    if not phone.startswith("+") or not phone[1:].isdigit() or not 7 <= len(phone[1:]) <= 15:
        raise ApiError(400, "VALIDATION_ERROR", "Provide a valid conversation phone number")
    existing = db.scalar(select(Escalation).where(
        Escalation.org_id == DEFAULT_ORG_ID, Escalation.idempotency_key == payload.idempotencyKey,
    ))
    if existing:
        if existing.phone != phone:
            raise ApiError(409, "CONFLICT", "This idempotency key belongs to another conversation")
        return _result(existing, _assigned_name(db, existing))

    url = chat_url(config, phone)
    team = _active_team(db)
    tagged_team = [(user, profile) for user, profile in team if profile.assigned_tags]
    assigned = _choose(db, tagged_team, payload.tags)
    # No eligible assignee (everyone away, at capacity, or no tag match):
    # the escalation is still recorded as unassigned and every active
    # owner/admin is alerted, tagged or not, so nothing lands silently.
    recipients = [assigned] if assigned else [
        user for user, _ in team
        if normalize_role(user.role) in (ROLE_OWNER, ROLE_ADMIN)
    ]
    escalation = Escalation(
        idempotency_key=payload.idempotencyKey, phone=phone, learner_name=payload.learnerName,
        summary=payload.summary, tags=payload.tags, priority=payload.priority,
        status="assigned" if assigned else "unassigned", assigned_user_id=assigned.id if assigned else None,
        email_status="pending" if recipients and escalation_policy(db, config)["notifyAssigneeEmail"] else "skipped",
    )
    db.add(escalation)
    db.flush()
    _notify(db, escalation, recipients, url)
    assigned_name = assigned.name if assigned else None
    assigned_email = assigned.email if assigned else None
    notified_names = [user.name for user in recipients]
    record_activity(db, type="escalation.created", summary="Learner escalation sent to team",
                    actor=actor_from_api_key(key), subject_type="escalation", subject_id=escalation.id,
                    meta={"assignedUserId": assigned.id if assigned else None, "recipientCount": len(recipients),
                          "assignedToName": assigned_name or "Admin team",
                          "assignedToEmail": assigned_email,
                          "notifiedMemberNames": notified_names,
                          "contactPhone": phone,
                          "initiatedByName": key.name,
                          "priority": payload.priority, "tags": payload.tags})
    db.commit()

    if recipients and escalation_policy(db, config)["notifyAssigneeEmail"]:
        delivered = 0
        failed_calls = 0
        undelivered = 0
        try:
            sender, ws = build_sender(db, config)
            for user in recipients:
                try:
                    open_url, resolve_url = escalation_action_urls(
                        config, escalation_id=escalation.id, user_id=user.id
                    )
                    result = await sender.send(
                        escalation_email(
                            to=user.email,
                            workspace_name=ws.workspace_name,
                            learner_name=payload.learnerName,
                            phone=phone,
                            priority=payload.priority,
                            tags=payload.tags,
                            summary=payload.summary,
                            open_url=open_url,
                            resolve_url=resolve_url,
                            link_ttl_hours=config.email_link_ttl_hours,
                        )
                    )
                    if result.delivered:
                        delivered += 1
                    else:
                        undelivered += 1
                except (EmailLinkConfigError, EmailSendError) as exc:
                    failed_calls += 1
                    logger.warning(
                        "Escalation email failed for %s recipient %s: %s",
                        escalation.id,
                        user.id,
                        type(exc).__name__,
                    )
        except (EmailConfigError, EmailLinkConfigError) as exc:
            failed_calls = len(recipients)
            logger.warning("Escalation email failed for %s: %s", escalation.id, type(exc).__name__)

        if delivered == len(recipients):
            escalation.email_status = "sent"
        elif delivered:
            # Some recipients were reached; never retry the whole batch and
            # risk spamming the ones who already got their links.
            escalation.email_status = "sent"
        elif failed_calls:
            escalation.email_status = "failed"
        else:
            escalation.email_status = "not_delivered"
        if escalation.email_status in ("failed", "not_delivered"):
            record_activity(db, type="escalation.email_failed", summary="Escalation email was not delivered",
                            actor=actor_from_api_key(key), subject_type="escalation", subject_id=escalation.id,
                            meta={"recipientCount": len(recipients), "provider": get_workspace_settings(db, config).email_provider,
                                  "contactPhone": phone, "assignedToName": assigned_name or "Admin team"})
        db.commit()
    return _result(escalation, assigned_name)


def pick_up(db: Session, escalation_id: str, user) -> str:
    escalation = db.get(Escalation, escalation_id)
    if escalation is None:
        raise ApiError(404, "NOT_FOUND", "Escalation not found")
    if escalation.assigned_user_id and escalation.assigned_user_id != user.id:
        raise ApiError(403, "FORBIDDEN", "This escalation is assigned to another member")
    if escalation.status == "unassigned" and normalize_role(user.role) not in (ROLE_OWNER, ROLE_ADMIN):
        raise ApiError(403, "FORBIDDEN", "Only an admin can pick up an unassigned escalation")
    if escalation.status == "picked_up":
        return escalation.status
    if escalation.status != "unassigned" and escalation.status != "assigned":
        raise ApiError(409, "CONFLICT", "Escalation cannot be picked up")
    escalation.assigned_user_id = user.id
    escalation.status = "picked_up"
    escalation.picked_up_at = utcnow()
    record_activity(db, type="escalation.picked_up", summary="Team member picked up escalation",
                    actor=actor_from_user(user), subject_type="escalation", subject_id=escalation.id,
                    meta={"assignedUserId": user.id, "assignedToName": user.name,
                          "assignedToEmail": user.email, "contactPhone": escalation.phone})
    db.commit()
    return escalation.status


def resolve_escalation(db: Session, escalation_id: str, user: AuthenticatedUser | User) -> str:
    """Close an escalation; this is what releases the member's open load.

    Only the assignee or an admin/owner may resolve it. Resolving is
    idempotent because retries (or a second admin clicking) must not fail."""
    escalation = db.get(Escalation, escalation_id)
    if escalation is None:
        raise ApiError(404, "NOT_FOUND", "Escalation not found")
    if escalation.assigned_user_id and escalation.assigned_user_id != user.id and not can_manage(user):
        raise ApiError(403, "FORBIDDEN", "This escalation belongs to another member")
    if not escalation.assigned_user_id and not can_manage(user):
        raise ApiError(403, "FORBIDDEN", "Only an admin can resolve an unassigned escalation")
    if escalation.status == "resolved":
        return escalation.status
    # Unassigned fallbacks are handled directly by the resolving admin.
    escalation.assigned_user_id = escalation.assigned_user_id or user.id
    escalation.status = "resolved"
    escalation.resolved_at = utcnow()
    # Capture the completed count now (surfaced later in analytics/detail); the
    # team table stays focused on live routing state.
    profile = db.get(TeamProfile, escalation.assigned_user_id)
    if profile is not None:
        profile.handled_total = (profile.handled_total or 0) + 1
    record_activity(db, type="escalation.resolved", summary="Learner escalation resolved",
                    actor=actor_from_user(user), subject_type="escalation", subject_id=escalation.id,
                    meta={"contactPhone": escalation.phone, "resolvedByName": user.name})
    db.commit()
    return escalation.status


def open_from_email(db: Session, escalation_id: str, user: User) -> str:
    """Claim an escalation from a signed email link; returns its chat phone."""
    pick_up(db, escalation_id, user)
    mark_escalation_read(db, escalation_id, user.id)
    escalation = db.get(Escalation, escalation_id)
    if escalation is None:
        raise ApiError(404, "NOT_FOUND", "Escalation not found")
    return escalation.phone


def resolve_from_email(db: Session, escalation_id: str, user: User) -> str:
    """Resolve an escalation from a signed email link and clear their inbox."""
    status = resolve_escalation(db, escalation_id, user)
    mark_escalation_read(db, escalation_id, user.id)
    return status
