"""Sync and read WhatsApp templates from Kipps for preview/sending."""

from __future__ import annotations

import logging
from typing import Any

from kflow_db import WhatsAppTemplate, utcnow
from kflow_kipps_client import KippsClient, KippsConfig, KippsError
from sqlalchemy import select
from sqlalchemy.orm import Session

from kflow_api.config import Settings
from kflow_api.plugins.errors import ApiError
from kflow_api.schemas.whatsapp_templates import WhatsAppTemplateOut, WhatsAppTemplatesOut, WhatsAppTemplatesSyncOut

logger = logging.getLogger("kflow.whatsapp_templates")


def _client(config: Settings) -> KippsClient:
    missing = []
    if not config.kipps_api_token.strip():
        missing.append("KIPPS_API_TOKEN (or KIPPS)")
    if not config.kipps_agent_uuid.strip():
        missing.append("KIPPS_AGENT_UUID")
    if missing:
        raise ApiError(503, "KIPPS_NOT_CONFIGURED", f"Missing Kipps config: {', '.join(missing)}")
    return KippsClient(KippsConfig(
        base_url=config.kipps_api_base_url,
        api_key=config.kipps_api_token,
        timeout_seconds=config.kipps_api_timeout_seconds,
        max_retries=0,
    ))


def _row_to_out(row: WhatsAppTemplate) -> WhatsAppTemplateOut:
    return WhatsAppTemplateOut(
        templateId=row.template_id,
        name=row.name,
        language=row.language,
        status=row.status,
        category=row.category,
        components=row.components or [],
        syncedAt=row.synced_at,
    )


def list_templates(db: Session) -> WhatsAppTemplatesOut:
    rows = list(db.scalars(select(WhatsAppTemplate).order_by(WhatsAppTemplate.name.asc(), WhatsAppTemplate.language.asc())))
    synced_at = max((r.synced_at for r in rows), default=None)
    return WhatsAppTemplatesOut(templates=[_row_to_out(r) for r in rows], syncedAt=synced_at, count=len(rows))


def sync_templates(db: Session, config: Settings) -> WhatsAppTemplatesSyncOut:
    client = _client(config)
    try:
        items = client.list_whatsapp_templates(whatsapp_agent_id=config.kipps_agent_uuid)
    except KippsError as exc:
        logger.warning("WhatsApp template sync failed", extra={"error_type": type(exc).__name__})
        raise ApiError(502, "KIPPS_REQUEST_FAILED", f"Could not fetch templates: {exc}") from exc

    now = utcnow()
    seen: set[tuple[str, str]] = set()
    synced = 0
    for item in items:
        if not isinstance(item, dict):
            continue
        template_id = str(item.get("id") or "")
        name = str(item.get("name") or "").strip()
        language = str(item.get("language") or "en").strip() or "en"
        if not name:
            continue
        key = (template_id or name, language)
        seen.add(key)
        components = item.get("components") if isinstance(item.get("components"), list) else []
        row = db.scalar(select(WhatsAppTemplate).where(
            WhatsAppTemplate.template_id == template_id,
            WhatsAppTemplate.language == language,
        ))
        if row is None:
            row = WhatsAppTemplate(template_id=template_id, language=language)
            db.add(row)
        row.name = name
        row.status = str(item.get("status") or "")
        row.category = str(item.get("category") or "")
        row.components = components
        row.raw = item
        row.synced_at = now
        synced += 1

    # Remove templates no longer returned (for this org's default scope).
    existing = list(db.scalars(select(WhatsAppTemplate)))
    for row in existing:
        if (row.template_id or row.name, row.language) not in seen:
            db.delete(row)

    db.commit()
    out = list_templates(db)
    return WhatsAppTemplatesSyncOut(**out.model_dump(), synced=synced)
