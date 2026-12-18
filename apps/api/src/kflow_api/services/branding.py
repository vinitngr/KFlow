from __future__ import annotations

from sqlalchemy.orm import Session

from kflow_api.plugins.errors import ApiError
from kflow_api.services.activity import ActorRef, record_activity
from kflow_db import WorkspaceSettings, utcnow

MAX_LOGO_BYTES = 256 * 1024
# SVG is allowed because only admins upload here, but it is served with a
# strict CSP (see routes/branding.py) so inline scripts cannot run.
ALLOWED_LOGO_TYPES = frozenset({"image/svg+xml", "image/png", "image/jpeg", "image/webp"})

LOGO_URL = "/api/branding/logo"


def save_logo(db: Session, ws: WorkspaceSettings, *, content: bytes, mime: str, actor: ActorRef | None = None) -> None:
    if mime not in ALLOWED_LOGO_TYPES:
        raise ApiError(
            400,
            "VALIDATION_ERROR",
            "Logo must be an SVG, PNG, JPEG or WebP image",
        )
    if not content:
        raise ApiError(400, "VALIDATION_ERROR", "Logo file is empty")
    if len(content) > MAX_LOGO_BYTES:
        raise ApiError(400, "VALIDATION_ERROR", "Logo must be 256 KB or smaller")
    if ws.logo_data == content and ws.logo_mime == mime:
        return
    record_activity(db, type="settings.logo_updated", summary="Workspace logo updated", actor=actor,
                    subject_type="settings", subject_id="branding")
    ws.logo_mime = mime
    ws.logo_data = content
    ws.logo_updated_at = utcnow()
    ws.updated_at = utcnow()
    db.commit()


def clear_logo(db: Session, ws: WorkspaceSettings, *, actor: ActorRef | None = None) -> None:
    if ws.logo_data is None:
        return
    record_activity(db, type="settings.logo_removed", summary="Workspace logo removed", actor=actor,
                    subject_type="settings", subject_id="branding")
    ws.logo_mime = None
    ws.logo_data = None
    ws.logo_updated_at = None
    ws.updated_at = utcnow()
    db.commit()


def has_logo(ws: WorkspaceSettings) -> bool:
    return ws.logo_data is not None
