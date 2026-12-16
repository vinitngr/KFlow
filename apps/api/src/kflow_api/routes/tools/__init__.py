from __future__ import annotations

from fastapi import APIRouter

from kflow_api.routes.tools.courses import router as courses_router
from kflow_api.routes.tools.demand import router as demand_router
from kflow_api.routes.tools.payments import router as payments_router
from kflow_api.routes.tools.ping import router as ping_router

router = APIRouter()
router.include_router(ping_router)
router.include_router(courses_router)
router.include_router(payments_router)
router.include_router(demand_router)
