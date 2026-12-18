from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from kflow_api.plugins.dependencies import get_db, require_admin
from kflow_api.plugins.errors import ApiError
from kflow_api.schemas.admin import (
    ApiKeyCreateRequest,
    ApiKeyCreateResponse,
    ApiKeyListResponse,
    ApiKeyOut,
    ApiKeyRevokeResponse,
)
from kflow_api.services.api_keys import (
    generate_api_key,
    get_api_key,
    list_api_keys,
    revoke_api_key,
)
from kflow_api.services.activity import actor_from_user
from kflow_api.services.auth import AuthenticatedUser

router = APIRouter()


def _key_out(key) -> ApiKeyOut:
    return ApiKeyOut(
        id=key.id,
        name=key.name,
        prefix=key.prefix,
        createdAt=key.created_at,
        lastUsedAt=key.last_used_at,
        revokedAt=key.revoked_at,
    )


@router.get("/api-keys", response_model=ApiKeyListResponse)
def list_keys(user: AuthenticatedUser = Depends(require_admin), db: Session = Depends(get_db)) -> ApiKeyListResponse:
    """Metadata only: prefix + timestamps. Full tokens are never listed."""
    return ApiKeyListResponse(keys=[_key_out(key) for key in list_api_keys(db)])


@router.post("/api-keys", response_model=ApiKeyCreateResponse)
def create_key(
    payload: ApiKeyCreateRequest,
    user: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ApiKeyCreateResponse:
    key, raw_token = generate_api_key(db, name=payload.name, created_by=user.id)
    return ApiKeyCreateResponse(key=_key_out(key), token=raw_token)


@router.delete("/api-keys/{key_id}", response_model=ApiKeyRevokeResponse)
def revoke_key(
    key_id: str,
    user: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ApiKeyRevokeResponse:
    key = get_api_key(db, key_id)
    if key is None:
        raise ApiError(404, "NOT_FOUND", "Unknown API key")
    return ApiKeyRevokeResponse(key=_key_out(revoke_api_key(db, key, actor=actor_from_user(user))))
