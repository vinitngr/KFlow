"""Contacts admin API.

One `contacts` row per person across chat, orders, demos, and manual entry.
Course membership is read from enrollments, so creating a contact never
creates an enrollment.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from kflow_api.plugins.auth import get_current_user
from kflow_api.plugins.dependencies import get_db, require_admin
from kflow_api.schemas.contacts import (
    ContactCreateRequest,
    ContactDetailResponse,
    ContactListResponse,
)
from kflow_api.services import contacts as contact_service
from kflow_api.services.auth import AuthenticatedUser

router = APIRouter(tags=["contacts"])


@router.get("/contacts", response_model=ContactListResponse)
def list_contacts(
    search: str | None = Query(default=None, max_length=120),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    viewer: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ContactListResponse:
    """Search by name, phone, or email; newest contacts first."""
    rows, total = contact_service.list_contacts(db, search=search, limit=limit, offset=offset)
    return ContactListResponse(
        contacts=[contact_service.contact_out(db, contact) for contact in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post("/contacts", response_model=ContactDetailResponse, status_code=status.HTTP_201_CREATED)
def create_contact(
    payload: ContactCreateRequest,
    actor: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ContactDetailResponse:
    """Add a contact manually. Phone numbers are unique per person."""
    contact = contact_service.create_contact(db, payload)
    return ContactDetailResponse(contact=contact_service.contact_out(db, contact))


@router.get("/contacts/{contact_id}", response_model=ContactDetailResponse)
def get_contact(
    contact_id: str,
    viewer: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ContactDetailResponse:
    """One contact with its course and batch references."""
    contact = contact_service.contact_or_404(db, contact_id)
    return ContactDetailResponse(contact=contact_service.contact_out(db, contact))
