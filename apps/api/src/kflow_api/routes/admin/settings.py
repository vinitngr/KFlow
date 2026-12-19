from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from kflow_api.config import Settings
from kflow_api.plugins.auth import get_current_user
from kflow_api.plugins.dependencies import get_db, get_settings, require_admin
from kflow_api.schemas.admin import AdminSettingsResponse, WorkspacePatchIn
from kflow_api.services.auth import AuthenticatedUser
from kflow_api.services.settings import (
    admin_settings_response,
    apply_patch,
    available_email_providers,
    brevo_key_of,
    get_workspace_settings,
)

router = APIRouter()


@router.get("/settings", response_model=AdminSettingsResponse)
def get_settings_doc(
    user: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
    config: Settings = Depends(get_settings),
) -> AdminSettingsResponse:
    """Viewable by any signed-in user (read-only for non-admins)."""
    ws = get_workspace_settings(db, config)
    return admin_settings_response(db, ws, config)


@router.patch("/settings", response_model=AdminSettingsResponse)
def patch_settings(
    payload: WorkspacePatchIn,
    user: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
    config: Settings = Depends(get_settings),
) -> AdminSettingsResponse:
    """Full-settings patch, admin only. Sections the client omits stay as-is."""
    ws = get_workspace_settings(db, config)
    apply_patch(
        db,
        ws,
        payload,
        actor_id=user.id,
        available_providers_list=available_email_providers(config),
        brevo_configured=bool(brevo_key_of(ws, config)),
    )
    return admin_settings_response(db, ws, config)
