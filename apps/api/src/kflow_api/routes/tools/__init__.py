from __future__ import annotations

from fastapi import APIRouter

from kflow_api.routes.tools.ping import router as ping_router

router = APIRouter()
router.include_router(ping_router)
