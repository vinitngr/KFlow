from __future__ import annotations

import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session

from kflow_db import ApiKey, Organization, utcnow

from .auth import hash_token
from .activity import ActorRef, actor_from_id, record_activity

# The raw token is `kflow_live_<43 urlsafe chars>`. `prefix` stores a short
# display head so the dashboard can show the key without ever seeing it whole.
KEY_PREFIX = "kflow_live_"
PREFIX_DISPLAY_CHARS = 8


def generate_api_key(db: Session, *, name: str, created_by: str | None) -> tuple[ApiKey, str]:
    """Create a key. Returns (row, raw_token) — the raw token exists only in
    the response of the create call and is never persisted or logged."""
    raw_token = f"{KEY_PREFIX}{secrets.token_urlsafe(24)}"
    key = ApiKey(
        name=name.strip() or "API key",
        prefix=raw_token[: len(KEY_PREFIX) + PREFIX_DISPLAY_CHARS],
        token_hash=hash_token(raw_token),
        created_by=created_by,
    )
    db.add(key)
    db.flush()
    record_activity(db, type="settings.api_key_created", summary="API key created",
                    actor=actor_from_id(db, created_by), subject_type="api_key", subject_id=key.id,
                    subject_label=key.name)
    db.commit()
    db.refresh(key)
    return key, raw_token


def list_api_keys(db: Session, *, include_revoked: bool = False) -> list[ApiKey]:
    stmt = select(ApiKey).order_by(ApiKey.created_at.desc())
    if not include_revoked:
        stmt = stmt.where(ApiKey.revoked_at.is_(None))
    return list(db.scalars(stmt))


def get_api_key(db: Session, key_id: str) -> ApiKey | None:
    return db.get(ApiKey, key_id)


def revoke_api_key(db: Session, key: ApiKey, *, actor: ActorRef | None = None) -> ApiKey:
    if key.revoked_at is None:
        key.revoked_at = utcnow()
        record_activity(db, type="settings.api_key_revoked", summary="API key revoked",
                        actor=actor, subject_type="api_key", subject_id=key.id, subject_label=key.name)
        db.commit()
        db.refresh(key)
    return key


def organization_for_key(db: Session, key: ApiKey) -> Organization | None:
    """The workspace an API key belongs to, resolved from the key's `org_id`.
    Deliberately not a hardcoded org name, so per-organization keys keep
    resolving correctly if multi-tenant support arrives."""
    return db.get(Organization, key.org_id)


def resolve_api_key(db: Session, raw_token: str | None) -> ApiKey | None:
    """Verify a presented key. Returns the row when active; also records
    last_used_at so the dashboard can show real usage metadata."""
    if not raw_token:
        return None
    key = db.scalar(select(ApiKey).where(ApiKey.token_hash == hash_token(raw_token)))
    if key is None or key.revoked_at is not None:
        return None
    key.last_used_at = utcnow()
    db.commit()
    return key
