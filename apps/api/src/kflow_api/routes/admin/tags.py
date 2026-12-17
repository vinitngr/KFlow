"""Admin tag + contact-sync API.

Local tags are the source of truth; Kipps tag/contact updates through
`tag_sync` / `contact_sync` are best-effort mirrors. Reads are open to any
signed-in teammate, while mutations require an admin.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from kflow_api.config import Settings
from kflow_api.plugins.auth import get_current_user
from kflow_api.plugins.dependencies import get_db, get_settings, require_admin
from kflow_api.plugins.errors import ApiError
from kflow_api.schemas.contacts import ContactDetailResponse
from kflow_api.schemas.tags import (
    ContactSyncResponse,
    ContactTagAssignRequest,
    TagCreateRequest,
    TagDeletedResponse,
    TagDetailResponse,
    TagListResponse,
)
from kflow_api.services import contact_sync
from kflow_api.services import contacts as contact_service
from kflow_api.services import tag_sync
from kflow_api.services import tags as tag_service
from kflow_api.services.auth import AuthenticatedUser
from kflow_kipps_client import KippsError

logger = logging.getLogger("kflow.kipps_sync")

router = APIRouter(tags=["tags"])


@router.get("/tags", response_model=TagListResponse)
def list_tags(
    viewer: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TagListResponse:
    return TagListResponse(
        tags=[tag_service.tag_out(tag) for tag in tag_service.list_tags(db)]
    )


@router.post("/tags", response_model=TagDetailResponse, status_code=status.HTTP_201_CREATED)
def create_tag(
    payload: TagCreateRequest,
    actor: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
    config: Settings = Depends(get_settings),
) -> TagDetailResponse:
    """Create a manual tag and mirror it to Kipps when configured."""
    tag = tag_sync.create_tag(
        db,
        config,
        slug=payload.slug if payload.slug is not None else payload.name,
        name=payload.name,
        type="manual",
    )
    return TagDetailResponse(tag=tag_service.tag_out(tag))


@router.delete("/tags/{tag_id}", response_model=TagDeletedResponse)
def delete_tag(
    tag_id: str,
    actor: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
    config: Settings = Depends(get_settings),
) -> TagDeletedResponse:
    """Delete a manual/imported tag locally and remove the same Kipps tag."""
    tag = tag_service.tag_or_404(db, tag_id)
    if tag_service.is_derived_tag(tag):
        raise ApiError(
            409,
            "CONFLICT",
            "This tag follows its source record and can't be deleted here.",
        )
    tag_sync.delete_tag(db, config, tag_id=tag_id)
    return TagDeletedResponse(removedId=tag_id)


@router.post(
    "/contacts/{contact_id}/tags",
    response_model=ContactDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
def assign_contact_tag(
    contact_id: str,
    payload: ContactTagAssignRequest,
    actor: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
    config: Settings = Depends(get_settings),
) -> ContactDetailResponse:
    """Attach a manual tag to a contact and mirror the contact's tags."""
    contact_service.contact_or_404(db, contact_id)
    tag = tag_service.tag_or_404(db, payload.tagId)
    if tag.type != "manual":
        raise ApiError(
            409,
            "CONFLICT",
            "Only manual tags can be assigned from the admin panel.",
        )
    tag_sync.assign_contact_tag(
        db, config, contact_id=contact_id, tag_id=payload.tagId
    )
    contact = contact_service.contact_or_404(db, contact_id)
    return ContactDetailResponse(contact=contact_service.contact_out(db, contact))


@router.delete(
    "/contacts/{contact_id}/tags/{tag_id}",
    response_model=ContactDetailResponse,
)
def remove_contact_tag(
    contact_id: str,
    tag_id: str,
    actor: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
    config: Settings = Depends(get_settings),
) -> ContactDetailResponse:
    """Remove the manual assignment; source-owned tags stay with their record."""
    contact_service.contact_or_404(db, contact_id)
    tag_service.tag_or_404(db, tag_id)
    removed = tag_sync.remove_contact_tag(
        db, config, contact_id=contact_id, tag_id=tag_id
    )
    if not removed:
        sources = tag_service.contact_tag_sources(
            db, contact_id=contact_id, tag_id=tag_id
        )
        if sources:
            raise ApiError(
                409,
                "CONFLICT",
                "This tag is still held by its source record; change that record instead.",
            )
        raise ApiError(404, "NOT_FOUND", "This contact does not have that tag")
    contact = contact_service.contact_or_404(db, contact_id)
    return ContactDetailResponse(contact=contact_service.contact_out(db, contact))


@router.post("/contacts/sync", response_model=ContactSyncResponse)
def sync_contacts(
    actor: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
    config: Settings = Depends(get_settings),
) -> ContactSyncResponse:
    """Pull Kipps tags/contacts, then push every local contact and its tags."""
    try:
        summary = contact_sync.reconcile(db, config)
    except KippsError as exc:
        logger.warning(
            "Kipps sync failed",
            extra={
                "action": "sync_contacts",
                "error": type(exc).__name__,
                "status": getattr(exc, "status_code", None),
            },
        )
        raise ApiError(
            502, "UPSTREAM_ERROR", "Kipps sync failed. Local data is unchanged; try again later."
        ) from exc
    return ContactSyncResponse(summary=contact_sync.summary_out(summary))


@router.post("/contacts/{contact_id}/sync", response_model=ContactSyncResponse)
def sync_contact(
    contact_id: str,
    actor: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
    config: Settings = Depends(get_settings),
) -> ContactSyncResponse:
    """Sync the Kipps tag catalog and one contact's tags in both directions."""
    contact_service.contact_or_404(db, contact_id)
    try:
        summary = contact_sync.sync_contact(db, config, contact_id)
    except KippsError as exc:
        logger.warning(
            "Kipps sync failed",
            extra={
                "action": "sync_contact",
                "error": type(exc).__name__,
                "status": getattr(exc, "status_code", None),
            },
        )
        raise ApiError(
            502, "UPSTREAM_ERROR", "Kipps sync failed. Local data is unchanged; try again later."
        ) from exc
    return ContactSyncResponse(summary=contact_sync.summary_out(summary))
