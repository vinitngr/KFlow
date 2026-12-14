from __future__ import annotations

from datetime import timedelta

import pytest
from kflow_db import Base, create_engine_from_url, create_session_factory, utcnow

from kflow_api.services.auth import (
    authenticate,
    consume_password_token,
    create_password_token,
    create_session,
    create_user,
    get_user_by_email,
    hash_password,
    hash_token,
    normalize_email,
    resolve_session,
    revoke_session,
    revoke_user_sessions,
    set_password,
    verify_password,
)


@pytest.fixture()
def db_factory():
    engine = create_engine_from_url("sqlite://")
    Base.metadata.create_all(engine)
    return create_session_factory(engine)


def test_password_hash_roundtrip() -> None:
    digest = hash_password("s3cret-passw0rd")
    assert digest != "s3cret-passw0rd"
    assert verify_password("s3cret-passw0rd", digest)
    assert not verify_password("wrong-password", digest)


def test_verify_password_rejects_missing_or_garbled_hash() -> None:
    assert not verify_password("x", None)
    assert not verify_password("x", "")
    assert not verify_password("x", "not-a-real-argon2-hash")


def test_normalize_email() -> None:
    assert normalize_email("  A@Example.COM ") == "a@example.com"


def test_create_user_defaults(db_factory) -> None:
    with db_factory() as db:
        user = create_user(db, email="New@Example.com", name="  New  ")
        assert user.email == "new@example.com"
        assert user.name == "New"
        assert user.role == "Member"
        assert user.password_hash is None


def test_authenticate_rejects_unknown_inactive_and_bad_password(db_factory) -> None:
    with db_factory() as db:
        user = create_user(db, email="a@example.com", name="A", password="good-pass")
        assert authenticate(db, "a@example.com", "good-pass") == user
        assert authenticate(db, "missing@example.com", "good-pass") is None
        assert authenticate(db, "a@example.com", "bad-pass") is None

        user.is_active = False
        db.commit()
        assert authenticate(db, "a@example.com", "good-pass") is None


def test_session_resolve_and_expiry(db_factory) -> None:
    with db_factory() as db:
        user = create_user(db, email="a@example.com", name="A")
        raw = create_session(db, user, ttl_hours=1)

    assert resolve_session(db_factory, raw) is not None
    assert resolve_session(db_factory, "no-such-token") is None
    assert resolve_session(db_factory, None) is None
    # Raw token is never stored in the clear.
    assert hash_token(raw) != raw


def test_session_expires(db_factory) -> None:
    from kflow_db import AuthSession

    with db_factory() as db:
        user = create_user(db, email="a@example.com", name="A")
        raw = create_session(db, user, ttl_hours=1)
        db.refresh(user)
        row = db.query(AuthSession).filter(AuthSession.token_hash == hash_token(raw)).one()
        row.expires_at = utcnow() - timedelta(seconds=1)
        db.commit()

    assert resolve_session(db_factory, raw) is None


def test_revoke_session_and_user_sessions(db_factory) -> None:
    with db_factory() as db:
        user = create_user(db, email="a@example.com", name="A")
        first = create_session(db, user, ttl_hours=1)
        second = create_session(db, user, ttl_hours=1)

        revoke_session(db, first)
        assert resolve_session(db_factory, first) is None
        assert resolve_session(db_factory, second) is not None

        revoke_user_sessions(db, user.id)
        assert resolve_session(db_factory, second) is None


def test_password_token_single_use_and_purpose_scoped(db_factory) -> None:
    with db_factory() as db:
        user = create_user(db, email="a@example.com", name="A")
        first = create_password_token(db, user, purpose="setup", ttl_minutes=5)
        second = create_password_token(db, user, purpose="setup", ttl_minutes=5)

        # Issuing a new token invalidates the earlier one of the same purpose.
        assert consume_password_token(db, first, purpose="setup") is None
        assert consume_password_token(db, second, purpose="setup") == user

        # Single use: second consume fails.
        assert consume_password_token(db, second, purpose="setup") is None


def test_password_token_wrong_purpose_fails(db_factory) -> None:
    with db_factory() as db:
        user = create_user(db, email="a@example.com", name="A")
        raw = create_password_token(db, user, purpose="setup", ttl_minutes=5)
        assert consume_password_token(db, raw, purpose="reset") is None
        assert consume_password_token(db, raw, purpose="setup") == user


def test_password_token_expiry(db_factory) -> None:
    from kflow_db import PasswordToken

    with db_factory() as db:
        user = create_user(db, email="a@example.com", name="A")
        raw = create_password_token(db, user, purpose="reset", ttl_minutes=5)
        row = db.query(PasswordToken).filter(PasswordToken.token_hash == hash_token(raw)).one()
        row.expires_at = utcnow() - timedelta(seconds=1)
        db.commit()
        assert consume_password_token(db, raw, purpose="reset") is None


def test_get_user_by_email_and_set_password(db_factory) -> None:
    with db_factory() as db:
        create_user(db, email="a@example.com", name="A", password="old-pass")
        user = get_user_by_email(db, " A@Example.COM ")
        assert user is not None
        assert verify_password("old-pass", user.password_hash)

        set_password(db, user, "new-pass")
        db.refresh(user)
        assert verify_password("new-pass", user.password_hash)
        assert not verify_password("old-pass", user.password_hash)


def test_consume_token_requires_existing_user(db_factory) -> None:
    with db_factory() as db:
        user = create_user(db, email="a@example.com", name="A")
        raw = create_password_token(db, user, purpose="setup", ttl_minutes=5)

    with db_factory() as db:
        victim = get_user_by_email(db, "a@example.com")
        assert victim is not None
        # The token row is tied to the user; deleting the user drops it (cascade).
        db.delete(victim)
        db.commit()
        assert consume_password_token(db, raw, purpose="setup") is None


def test_hash_token_is_stable_hex() -> None:
    assert hash_token("abc") == hash_token("abc")
    assert len(hash_token("abc")) == 64
    assert hash_token("abc") != hash_token("abd")


def test_authenticate_uses_normalized_email(db_factory) -> None:
    with db_factory() as db:
        create_user(db, email="mixed@Example.com", name="M", password="pass")
        found = get_user_by_email(db, "MIXED@example.com")
        assert found is not None
        assert authenticate(db, "mixed@example.com ", "pass") is found


def test_token_ttl_config_is_respected(db_factory) -> None:
    from kflow_db import PasswordToken

    with db_factory() as db:
        user = create_user(db, email="a@example.com", name="A")
        create_password_token(db, user, purpose="setup", ttl_minutes=30)
        row = db.query(PasswordToken).one()
        assert row.expires_at > utcnow() + timedelta(minutes=29)
        assert row.expires_at <= utcnow() + timedelta(minutes=31)
