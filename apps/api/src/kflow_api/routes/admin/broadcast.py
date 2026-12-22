"""Admin broadcast template list/send endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from kflow_api.config import Settings
from kflow_api.plugins.dependencies import get_db, get_settings, require_admin
from kflow_api.schemas.broadcast import BroadcastSendIn, BroadcastSendOut, BroadcastTemplatesOut
from kflow_api.services import broadcast as broadcast_service

router = APIRouter(prefix="/broadcast", tags=["admin-broadcast"])


@router.get("/templates", response_model=BroadcastTemplatesOut)
def list_templates(_user=Depends(require_admin)) -> BroadcastTemplatesOut:
    return broadcast_service.list_templates()


@router.post("/send", response_model=BroadcastSendOut)
def send(
    payload: BroadcastSendIn,
    db: Session = Depends(get_db),
    config: Settings = Depends(get_settings),
    _user=Depends(require_admin),
) -> BroadcastSendOut:
    return broadcast_service.send_broadcast(db, config, payload)
