from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from kflow_api.plugins.auth import get_current_user
from kflow_api.plugins.dependencies import get_db
from kflow_api.schemas.team_requests import TeamRequestList, TeamRequestOut
from kflow_api.services.auth import AuthenticatedUser
from kflow_api.services.team_requests import (
    list_team_requests,
    reopen_team_request,
    resolve_team_request,
)

router = APIRouter(tags=["requests"])


@router.get("/requests", response_model=TeamRequestList)
def list_all(
    actor: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TeamRequestList:
    return TeamRequestList(requests=list_team_requests(db))


@router.post("/requests/{request_id}/resolve", response_model=TeamRequestOut)
def resolve(
    request_id: str,
    actor: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TeamRequestOut:
    return resolve_team_request(db, request_id, actor)


@router.post("/requests/{request_id}/reopen", response_model=TeamRequestOut)
def reopen(
    request_id: str,
    _actor: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TeamRequestOut:
    return reopen_team_request(db, request_id)
