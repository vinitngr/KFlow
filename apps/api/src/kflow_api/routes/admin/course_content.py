"""Syllabus modules and course asset metadata.

Uploads are not handled here yet: an asset is a name/kind/size row the agent can
reference. Chunking and embeddings arrive with the knowledge-base module.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from kflow_api.plugins.dependencies import get_db, require_admin
from kflow_api.schemas.course_inputs import AssetRequest, SyllabusModuleRequest
from kflow_api.schemas.course_outputs import (
    AssetDeletedResponse,
    AssetResponse,
    SyllabusResponse,
)
from kflow_api.services import course_content as content_service
from kflow_api.services import courses as course_service
from kflow_api.services.auth import AuthenticatedUser
from kflow_api.services.course_serializers import asset_out, module_out

router = APIRouter(tags=["courses"])


@router.post(
    "/courses/{course_id}/syllabus",
    response_model=SyllabusResponse,
    status_code=status.HTTP_201_CREATED,
)
def append_module(
    course_id: str,
    payload: SyllabusModuleRequest,
    actor: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> SyllabusResponse:
    """Append a module at the end of the syllabus."""
    course_service.course_or_404(db, course_id)
    modules = content_service.append_module(db, course_id, payload)
    return SyllabusResponse(modules=[module_out(module) for module in modules])


@router.delete("/courses/{course_id}/syllabus/{module_id}", response_model=SyllabusResponse)
def delete_module(
    course_id: str,
    module_id: str,
    actor: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> SyllabusResponse:
    """Delete a module and reindex the remaining `order` values."""
    course_service.course_or_404(db, course_id)
    modules = content_service.delete_module(db, course_id, module_id)
    return SyllabusResponse(modules=[module_out(module) for module in modules])


@router.post(
    "/courses/{course_id}/files",
    response_model=AssetResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_asset(
    course_id: str,
    payload: AssetRequest,
    actor: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AssetResponse:
    """Register course file metadata. No binary upload yet."""
    course_service.course_or_404(db, course_id)
    return AssetResponse(asset=asset_out(content_service.add_asset(db, course_id, payload)))


@router.delete("/courses/{course_id}/files/{file_id}", response_model=AssetDeletedResponse)
def delete_asset(
    course_id: str,
    file_id: str,
    actor: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AssetDeletedResponse:
    course_service.course_or_404(db, course_id)
    asset = content_service.asset_or_404(db, course_id, file_id)
    return AssetDeletedResponse(removedId=content_service.delete_asset(db, asset))
