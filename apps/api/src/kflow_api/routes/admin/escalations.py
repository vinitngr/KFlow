"""Member inbox, pickup, and workspace escalation delivery settings."""

from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from kflow_api.config import Settings
from kflow_api.plugins.auth import get_current_user
from kflow_api.plugins.dependencies import get_db, get_settings, require_admin
from kflow_api.schemas.escalations import EscalationPolicyOut, NotificationActionOut, NotificationListOut, PickupOut
from kflow_api.services.auth import AuthenticatedUser
from kflow_api.services.escalations import escalation_policy, pick_up, save_escalation_policy
from kflow_api.services.notifications import list_notifications, mark_read, notifications_after

router = APIRouter()


@router.get("/escalation-settings", response_model=EscalationPolicyOut)
def get_escalation_settings(
    viewer: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
    config: Settings = Depends(get_settings),
) -> EscalationPolicyOut:
    return EscalationPolicyOut(**escalation_policy(db, config))


@router.put("/escalation-settings", response_model=EscalationPolicyOut)
def put_escalation_settings(
    payload: EscalationPolicyOut,
    viewer: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
    config: Settings = Depends(get_settings),
) -> EscalationPolicyOut:
    return EscalationPolicyOut(**save_escalation_policy(db, config, payload.model_dump(), viewer.id))


@router.get("/notifications", response_model=NotificationListOut)
def notifications(
    viewer: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationListOut:
    return NotificationListOut(notifications=list_notifications(db, viewer.id))


@router.post("/notifications/{notification_id}/read", response_model=NotificationActionOut)
def read_notification(
    notification_id: int,
    viewer: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationActionOut:
    return NotificationActionOut(notification=mark_read(db, notification_id, viewer.id))


@router.post("/escalations/{escalation_id}/pickup", response_model=PickupOut)
def pickup_escalation(
    escalation_id: str,
    viewer: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PickupOut:
    return PickupOut(status=pick_up(db, escalation_id, viewer))


@router.get("/notifications/stream")
async def notification_stream(
    request: Request,
    after: int = Query(default=0, ge=0),
    viewer: AuthenticatedUser = Depends(get_current_user),
) -> StreamingResponse:
    """SSE reads the database so delivery works across API workers."""
    factory = request.app.state.session_factory

    async def events():
        cursor = after
        while not await request.is_disconnected():
            with factory() as db:
                fresh = notifications_after(db, viewer.id, cursor)
            for item in fresh:
                cursor = max(cursor, item.id)
                yield f"id: {item.id}\ndata: {json.dumps(item.model_dump(mode='json'))}\n\n"
            if not fresh:
                yield ": keepalive\n\n"
            await asyncio.sleep(2)

    return StreamingResponse(events(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
