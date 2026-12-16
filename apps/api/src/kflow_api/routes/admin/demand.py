"""Admin demand-radar routes (dashboard)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from kflow_api.config import Settings
from kflow_api.plugins.auth import get_current_user
from kflow_api.plugins.dependencies import get_db, get_settings, require_admin
from kflow_api.schemas.demand import (
    DemandDeletedResponse,
    DemandListResponse,
    DemandSignalOut,
    DemandUpdateRequest,
)
from kflow_api.services import demand as demand_service
from kflow_api.services.auth import AuthenticatedUser

router = APIRouter(tags=["demand"])


@router.get("/demand", response_model=DemandListResponse)
def list_demand(
    viewer: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DemandListResponse:
    return demand_service.demand_list_out(db)


@router.get("/demand/{demand_id}", response_model=DemandSignalOut)
def get_demand(
    demand_id: str,
    viewer: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DemandSignalOut:
    return demand_service.demand_detail_out(db, demand_service.demand_or_404(db, demand_id))


@router.patch("/demand/{demand_id}", response_model=DemandSignalOut)
def update_demand(
    demand_id: str,
    payload: DemandUpdateRequest,
    actor: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> DemandSignalOut:
    signal = demand_service.demand_or_404(db, demand_id)
    return demand_service.demand_detail_out(db, demand_service.update_demand(db, signal, payload))


@router.delete("/demand/{demand_id}", response_model=DemandDeletedResponse)
def delete_demand(
    demand_id: str,
    actor: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
    config: Settings = Depends(get_settings),
) -> DemandDeletedResponse:
    topic = demand_service.demand_or_404(db, demand_id)
    return DemandDeletedResponse(
        removedId=demand_service.delete_demand(db, topic, config=config)
    )
