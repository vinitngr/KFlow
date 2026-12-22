"""Admin broadcast template list/send endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from kflow_api.config import Settings
from kflow_api.plugins.dependencies import get_db, get_settings, require_admin
from kflow_api.schemas.broadcast import BroadcastSendIn, BroadcastSendOut, BroadcastTemplatesOut
from kflow_api.schemas.whatsapp_templates import WhatsAppTemplatesOut, WhatsAppTemplatesSyncOut
from kflow_api.services import broadcast as broadcast_service
from kflow_api.services import whatsapp_templates as whatsapp_templates_service

router = APIRouter(prefix="/broadcast", tags=["admin-broadcast"])


@router.get("/templates", response_model=BroadcastTemplatesOut)
def list_templates(_user=Depends(require_admin)) -> BroadcastTemplatesOut:
    return broadcast_service.list_templates()


@router.get("/templates/whatsapp", response_model=WhatsAppTemplatesOut)
def list_whatsapp_templates(
    db: Session = Depends(get_db),
    _user=Depends(require_admin),
) -> WhatsAppTemplatesOut:
    return whatsapp_templates_service.list_templates(db)


@router.post("/templates/sync", response_model=WhatsAppTemplatesSyncOut)
def sync_whatsapp_templates(
    db: Session = Depends(get_db),
    config: Settings = Depends(get_settings),
    _user=Depends(require_admin),
) -> WhatsAppTemplatesSyncOut:
    return whatsapp_templates_service.sync_templates(db, config)


@router.post("/send", response_model=BroadcastSendOut)
def send(
    payload: BroadcastSendIn,
    db: Session = Depends(get_db),
    config: Settings = Depends(get_settings),
    _user=Depends(require_admin),
) -> BroadcastSendOut:
    return broadcast_service.send_broadcast(db, config, payload)
