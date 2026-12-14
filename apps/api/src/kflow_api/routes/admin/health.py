from __future__ import annotations

from fastapi import APIRouter, Depends

from kflow_api.plugins.auth import get_current_user
from kflow_api.services.auth import AuthenticatedUser

router = APIRouter()


@router.get("/health")
def admin_health(user: AuthenticatedUser = Depends(get_current_user)) -> dict[str, object]:
    return {
        "ok": True,
        "user": {
            "id": user.id,
            "email": user.email,
            "name": user.name,
            "role": user.role,
        },
    }
