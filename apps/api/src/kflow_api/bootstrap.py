from __future__ import annotations

import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from kflow_db import Base, create_engine_from_url, create_session_factory
from sqlalchemy.orm import Session

from kflow_api.config import Settings
from kflow_api.plugins.auth import AdminAuthMiddleware
from kflow_api.plugins.errors import register_error_handlers
from kflow_api.plugins.logging import RequestLoggingMiddleware, configure_logging
from kflow_api.plugins.request_context import RequestContextMiddleware
from kflow_api.routes.account import router as account_router
from kflow_api.routes.admin.router import router as admin_router
from kflow_api.routes.auth import router as auth_router
from kflow_api.routes.branding import router as branding_router
from kflow_api.services.api_keys import generate_api_key, list_api_keys
from kflow_api.services.auth import create_user, get_user_by_email
from kflow_api.services.settings import get_workspace_settings

logger = logging.getLogger("kflow.api")


def _ensure_sqlite_parent(database_url: str) -> None:
    prefix = "sqlite:///"
    if not database_url.startswith(prefix):
        return
    raw_path = database_url.removeprefix(prefix)
    if not raw_path or raw_path == ":memory:":
        return
    Path(raw_path).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)


def _bootstrap_user(session_factory, settings: Settings) -> None:
    email = settings.resolved_bootstrap_email
    password = settings.resolved_bootstrap_password
    if not email or not password:
        return
    with session_factory() as db:
        existing = get_user_by_email(db, email)
        if existing is not None:
            return
        create_user(
            db,
            email=email,
            name=settings.bootstrap_name,
            role=settings.bootstrap_role,
            password=password,
        )
        if settings.uses_dev_bootstrap:
            logger.info("Created development admin %s (set KFLOW_BOOTSTRAP_* to override)", email)
        else:
            logger.info("Created bootstrap user %s", email)


def _bootstrap_settings(session_factory, settings: Settings) -> None:
    """Create the workspace settings row and seed an env-provided Kipps key.
    The DB becomes the source of truth the moment its row exists."""
    with session_factory() as db:
        get_workspace_settings(db, settings)
        if settings.kipps_tool_key and not list_api_keys(db):
            generate_api_key(db, name="Kipps (from environment)", created_by=None)
            logger.info("Seeded the Kipps API key from the KIPPS_TOOL_KEY environment variable")


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    configure_logging(settings.log_level, settings.resolved_log_format)
    _ensure_sqlite_parent(settings.database_url)

    engine = create_engine_from_url(settings.database_url)
    session_factory = create_session_factory(engine)

    app = FastAPI(
        title="KFlow API",
        version="0.1.0",
        description="Auth and admin API for the KFlow dashboard.",
    )
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = session_factory

    if settings.auto_create_tables:
        Base.metadata.create_all(engine)
    _bootstrap_user(session_factory, settings)
    _bootstrap_settings(session_factory, settings)

    register_error_handlers(app)

    # Added first => innermost. Request context wraps it, then request logging,
    # then CORS.
    app.add_middleware(AdminAuthMiddleware)
    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(RequestLoggingMiddleware)
    if settings.allowed_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.allowed_origins,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    app.include_router(auth_router, prefix="/api/auth", tags=["auth"])
    app.include_router(account_router, prefix="/api/auth", tags=["account"])
    app.include_router(admin_router, prefix="/api/admin", tags=["admin"])
    app.include_router(branding_router, prefix="/api", tags=["branding"])

    @app.get("/health", tags=["system"])
    def health() -> dict[str, object]:
        return {"ok": True, "service": "kflow-api"}

    return app


def get_db_for_scripts(settings: Settings | None = None) -> tuple[Session, object]:
    """Small helper for one-off scripts; returns an open session and engine."""
    settings = settings or Settings()
    _ensure_sqlite_parent(settings.database_url)
    engine = create_engine_from_url(settings.database_url)
    Base.metadata.create_all(engine)
    return create_session_factory(engine)(), engine
