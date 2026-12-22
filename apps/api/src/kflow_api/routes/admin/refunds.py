from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from kflow_api.config import Settings
from kflow_api.plugins.auth import get_current_user
from kflow_api.plugins.dependencies import get_db, get_settings
from kflow_api.schemas.refunds import RefundAction, RefundCreate, RefundList, RefundOptions, RefundOut
from kflow_api.services.auth import AuthenticatedUser
from kflow_api.services.refund_actions import apply_refund_action
from kflow_api.services.refund_intake import create_refund
from kflow_api.services.refund_queries import list_refunds, refund_or_404, refund_out
from kflow_api.services.refund_options import refund_options

router = APIRouter(tags=["refunds"])


@router.get("/refunds/options", response_model=RefundOptions)
def options(phone: str, actor: AuthenticatedUser = Depends(get_current_user),
            db: Session = Depends(get_db)) -> RefundOptions:
    return refund_options(db, phone)


@router.get("/refunds", response_model=RefundList)
def list_all(actor: AuthenticatedUser = Depends(get_current_user), db: Session = Depends(get_db),
             config: Settings = Depends(get_settings)) -> RefundList:
    return list_refunds(db, config)


@router.get("/refunds/{refund_id}", response_model=RefundOut)
def detail(refund_id: str, actor: AuthenticatedUser = Depends(get_current_user), db: Session = Depends(get_db),
           config: Settings = Depends(get_settings)) -> RefundOut:
    return refund_out(db, refund_or_404(db, refund_id), config)


@router.post("/refunds", response_model=RefundOut)
def create(payload: RefundCreate, actor: AuthenticatedUser = Depends(get_current_user),
           db: Session = Depends(get_db), config: Settings = Depends(get_settings)) -> RefundOut:
    return refund_out(db, create_refund(db, config, payload, actor=actor), config)


@router.post("/refunds/{refund_id}/actions", response_model=RefundOut)
def act(refund_id: str, payload: RefundAction, actor: AuthenticatedUser = Depends(get_current_user),
        db: Session = Depends(get_db), config: Settings = Depends(get_settings)) -> RefundOut:
    return refund_out(db, apply_refund_action(db, config, refund_id, payload, actor), config)
