from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from kflow_api.config import Settings
from kflow_api.plugins.dependencies import get_db, get_settings, require_admin
from kflow_api.plugins.errors import ApiError
from kflow_api.schemas.admin import TestEmailRequest, TestEmailResponse
from kflow_api.services.auth import AuthenticatedUser
from kflow_api.services.email_delivery import build_sender, send_test_email
from kflow_email import EmailConfigError, EmailSendError

router = APIRouter()


@router.post("/settings/test-email", response_model=TestEmailResponse)
async def test_email(
    payload: TestEmailRequest | None = None,
    user: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
    config: Settings = Depends(get_settings),
) -> TestEmailResponse:
    """Send (or log) one email through the currently configured provider."""
    try:
        sender, ws = build_sender(db, config)
    except (EmailConfigError, EmailSendError) as exc:
        raise ApiError(400, "CONFIG_ERROR", str(exc)) from exc
    recipient = str(payload.to) if payload and payload.to else ws.support_email
    if not recipient:
        raise ApiError(400, "VALIDATION_ERROR", "Set a support email first, or pass a recipient")

    try:
        result = await send_test_email(sender, to=recipient, workspace_name=ws.workspace_name)
    except EmailConfigError as exc:
        raise ApiError(400, "CONFIG_ERROR", str(exc)) from exc
    except EmailSendError as exc:
        raise ApiError(502, "EMAIL_SEND_FAILED", str(exc)) from exc

    return TestEmailResponse(provider=result.provider, delivered=result.delivered, detail=result.detail)
