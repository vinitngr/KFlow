"""Signed, per-recipient escalation email action links.

Links live in plain email, so the token is the only proof of authority. Each
token is bound to one escalation, one recipient, one action and an expiry,
signed with HMAC-SHA256. No dashboard session is needed (or accepted): an
email client clicking the link is not signed in.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from dataclasses import dataclass

from kflow_api.config import Settings

ACTION_OPEN = "open"
ACTION_RESOLVE = "resolve"
ACTIONS = (ACTION_OPEN, ACTION_RESOLVE)

# Local development fallback so a link survives `--reload` restarts. Production
# must set KFLOW_EMAIL_LINK_SECRET; an unset secret fails closed there.
_DEV_FALLBACK_SECRET = b"kflow-development-email-link-secret"


class EmailLinkConfigError(Exception):
    """Raised when signing is attempted without a configured secret."""


class EmailLinkError(Exception):
    """Raised when a link token is malformed, tampered with, or expired."""


@dataclass(frozen=True)
class EscalationLinkToken:
    escalation_id: str
    user_id: str
    action: str
    expires_at: int


def _b64encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64decode(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(value + padding)


def _b64decode_strict(value: str) -> bytes:
    """Decode URL-safe base64 and reject non-canonical trailing bits.

    A shorter-than-4-byte-multiple base64 string can have nonzero padding bits
    that decoders ignore, so two different strings can decode to the same bytes.
    Rejecting non-canonical encodings keeps signatures tamper-evident.
    """
    raw = _b64decode(value)
    if _b64encode(raw) != value:
        raise ValueError("Non-canonical base64 encoding")
    return raw


def _secret(config: Settings) -> bytes:
    configured = config.email_link_secret.strip()
    if configured:
        return configured.encode("utf-8")
    if config.is_production:
        raise EmailLinkConfigError("KFLOW_EMAIL_LINK_SECRET is not configured")
    return _DEV_FALLBACK_SECRET


def _sign(config: Settings, payload: bytes) -> str:
    digest = hmac.new(_secret(config), payload, hashlib.sha256).digest()
    return _b64encode(digest)


def _action_payload(
    *, escalation_id: str, user_id: str, action: str, ttl_hours: int
) -> bytes:
    expires_at = int(time.time()) + ttl_hours * 3600
    return json.dumps(
        {
            "e": escalation_id,
            "u": user_id,
            "a": action,
            "x": expires_at,
        },
        separators=(",", ":"),
    ).encode("utf-8")


def sign_escalation_action(
    config: Settings,
    *,
    escalation_id: str,
    user_id: str,
    action: str,
    ttl_hours: int | None = None,
) -> str:
    if action not in ACTIONS:
        raise ValueError(f"Unknown escalation action: {action!r}")
    hours = config.email_link_ttl_hours if ttl_hours is None else ttl_hours
    payload = _action_payload(
        escalation_id=escalation_id,
        user_id=user_id,
        action=action,
        ttl_hours=hours,
    )
    return f"{_b64encode(payload)}.{_sign(config, payload)}"


def verify_escalation_action(config: Settings, token: str) -> EscalationLinkToken:
    try:
        encoded, signature = token.split(".", 1)
        payload = _b64decode_strict(encoded)
        provided = _b64decode_strict(signature)
        expected = _b64decode_strict(_sign(config, payload))
    except EmailLinkConfigError:
        raise
    except Exception as exc:  # malformed base64 / missing separator
        raise EmailLinkError("Invalid link") from exc

    if not hmac.compare_digest(provided, expected):
        raise EmailLinkError("Invalid link")
    try:
        data = json.loads(payload)
        escalation_id = str(data["e"])
        user_id = str(data["u"])
        action = str(data["a"])
        expires_at = int(data["x"])
    except (ValueError, KeyError, TypeError) as exc:
        raise EmailLinkError("Invalid link") from exc
    if action not in ACTIONS:
        raise EmailLinkError("Invalid link")
    if expires_at < int(time.time()):
        raise EmailLinkError("Link expired")
    return EscalationLinkToken(
        escalation_id=escalation_id,
        user_id=user_id,
        action=action,
        expires_at=expires_at,
    )


def escalation_action_url(config: Settings, token: str) -> str:
    return f"{config.api_public_url.rstrip('/')}/api/email-actions/escalations/{token}"


def escalation_action_urls(
    config: Settings, *, escalation_id: str, user_id: str
) -> tuple[str, str]:
    """Open/claim and mark-resolved URLs for one email recipient."""
    open_token = sign_escalation_action(
        config, escalation_id=escalation_id, user_id=user_id, action=ACTION_OPEN
    )
    resolve_token = sign_escalation_action(
        config, escalation_id=escalation_id, user_id=user_id, action=ACTION_RESOLVE
    )
    return (
        escalation_action_url(config, open_token),
        escalation_action_url(config, resolve_token),
    )
