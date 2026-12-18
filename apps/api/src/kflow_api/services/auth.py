from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from kflow_db import AuthSession, PasswordToken, User, utcnow
from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.orm import Session, sessionmaker

from kflow_api.services.activity import actor_from_user, record_activity

PASSWORD_HASHER = PasswordHasher()


@dataclass(frozen=True)
class AuthenticatedUser:
    id: str
    email: str
    name: str
    role: str
    hue: str | None
    # Populated by resolve_session so /api/auth/me can return profile detail.
    created_at: datetime | None = None
    updated_at: datetime | None = None


def normalize_email(email: str) -> str:
    return email.strip().lower()


def hash_password(password: str) -> str:
    return PASSWORD_HASHER.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    if not password_hash:
        return False
    try:
        return PASSWORD_HASHER.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def get_user_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == normalize_email(email)))


def get_user_by_id(db: Session, user_id: str) -> User | None:
    return db.get(User, user_id)


def create_user(
    db: Session,
    *,
    email: str,
    name: str,
    role: str = "Mentor",
    hue: str | None = None,
    password: str | None = None,
) -> User:
    user = User(
        email=normalize_email(email),
        name=name.strip() or normalize_email(email).split("@", 1)[0],
        role=role.strip() or "Mentor",
        hue=hue,
        password_hash=hash_password(password) if password else None,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def authenticate(db: Session, email: str, password: str) -> User | None:
    user = get_user_by_email(db, email)
    if not user or not user.is_active or not verify_password(password, user.password_hash):
        return None
    return user


def purge_inactive_sessions(db: Session, user_id: str) -> None:
    """Delete revoked/expired rows for a user so the table does not grow forever."""
    db.execute(
        delete(AuthSession).where(
            AuthSession.user_id == user_id,
            or_(
                AuthSession.revoked_at.is_not(None),
                AuthSession.expires_at <= utcnow(),
            ),
        )
    )
    db.commit()


def create_session(
    db: Session,
    user: User,
    *,
    ttl_hours: int,
) -> str:
    purge_inactive_sessions(db, user.id)
    raw_token = secrets.token_urlsafe(48)
    db.add(
        AuthSession(
            user_id=user.id,
            token_hash=hash_token(raw_token),
            expires_at=utcnow() + timedelta(hours=ttl_hours),
        )
    )
    record_activity(db, type="auth.login", summary="Team member signed in",
                    actor=actor_from_user(user), subject_type="team", subject_id=user.id)
    db.commit()
    return raw_token


def resolve_session(
    session_factory: sessionmaker[Session],
    raw_token: str | None,
) -> AuthenticatedUser | None:
    if not raw_token:
        return None
    with session_factory() as db:
        auth_session = db.scalar(
            select(AuthSession).where(AuthSession.token_hash == hash_token(raw_token))
        )
        if not auth_session:
            return None
        if auth_session.revoked_at is not None or auth_session.expires_at <= utcnow():
            return None
        user = auth_session.user
        if not user.is_active:
            return None
        return AuthenticatedUser(
            id=user.id,
            email=user.email,
            name=user.name,
            role=user.role,
            hue=user.hue,
            created_at=user.created_at,
            updated_at=user.updated_at,
        )


def revoke_session(db: Session, raw_token: str | None) -> None:
    if not raw_token:
        return
    session = db.scalar(select(AuthSession).where(
        AuthSession.token_hash == hash_token(raw_token),
        AuthSession.revoked_at.is_(None),
        AuthSession.expires_at > utcnow(),
    ))
    if session is None:
        return
    session.revoked_at = utcnow()
    record_activity(db, type="auth.logout", summary="Team member signed out",
                    actor=actor_from_user(session.user), subject_type="team", subject_id=session.user_id)
    db.commit()


def revoke_user_sessions(db: Session, user_id: str) -> None:
    db.execute(
        update(AuthSession)
        .where(AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=utcnow())
    )
    db.commit()


def last_login_at(db: Session, user_id: str) -> datetime | None:
    """Latest session creation for the user — the closest thing to "last login"
    without storing extra state."""
    return db.scalar(select(func.max(AuthSession.created_at)).where(AuthSession.user_id == user_id))


def list_sessions(db: Session, user_id: str) -> list[AuthSession]:
    """Active (not revoked, not expired) sessions, newest first."""
    stmt = (
        select(AuthSession)
        .where(
            AuthSession.user_id == user_id,
            AuthSession.revoked_at.is_(None),
            AuthSession.expires_at > utcnow(),
        )
        .order_by(AuthSession.created_at.desc())
    )
    return list(db.scalars(stmt))


def get_session(db: Session, user_id: str, session_id: str) -> AuthSession | None:
    return db.scalar(
        select(AuthSession).where(
            AuthSession.id == session_id,
            AuthSession.user_id == user_id,
        )
    )


def revoke_session_by_id(db: Session, auth_session: AuthSession) -> None:
    if auth_session.revoked_at is None:
        auth_session.revoked_at = utcnow()
        db.commit()


def revoke_other_sessions(db: Session, user_id: str, *, keep_token_hash: str | None) -> int:
    """Revoke every active session except the given token. Returns the count."""
    conditions = [AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None)]
    if keep_token_hash:
        conditions.append(AuthSession.token_hash != keep_token_hash)
    result = db.execute(update(AuthSession).where(*conditions).values(revoked_at=utcnow()))
    db.commit()
    return int(result.rowcount or 0)


def update_user_name(db: Session, user: User, name: str) -> None:
    user.name = name.strip() or user.name
    user.updated_at = utcnow()
    db.commit()
    db.refresh(user)


def create_password_token(
    db: Session,
    user: User,
    *,
    purpose: str,
    ttl_minutes: int,
) -> str:
    now = utcnow()
    db.execute(
        update(PasswordToken)
        .where(
            PasswordToken.user_id == user.id,
            PasswordToken.purpose == purpose,
            PasswordToken.used_at.is_(None),
        )
        .values(used_at=now)
    )
    raw_token = secrets.token_urlsafe(32)
    db.add(
        PasswordToken(
            user_id=user.id,
            token_hash=hash_token(raw_token),
            purpose=purpose,
            expires_at=now + timedelta(minutes=ttl_minutes),
        )
    )
    db.commit()
    return raw_token


def consume_password_token(
    db: Session,
    raw_token: str,
    *,
    purpose: str,
) -> User | None:
    token = db.scalar(
        select(PasswordToken).where(
            PasswordToken.token_hash == hash_token(raw_token),
            PasswordToken.purpose == purpose,
            PasswordToken.used_at.is_(None),
        )
    )
    if not token or token.expires_at <= utcnow():
        return None
    token.used_at = utcnow()
    db.commit()
    return token.user


def set_password(db: Session, user: User, password: str) -> None:
    user.password_hash = hash_password(password)
    db.commit()
