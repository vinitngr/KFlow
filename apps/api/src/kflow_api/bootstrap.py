from __future__ import annotations

import logging
import secrets
from datetime import timedelta
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import HTMLResponse, JSONResponse
from kflow_db import (
    Base,
    BootstrapState,
    DEFAULT_ORG_ID,
    DEFAULT_ORG_NAME,
    DemandTopic,
    Organization,
    TeamProfile,
    User,
    create_engine_from_url,
    create_session_factory,
    utcnow,
)
from sqlalchemy import func, select, text as sqlalchemy_text
from sqlalchemy.orm import Session

from kflow_api.config import Settings
from kflow_api.plugins.auth import AdminAuthMiddleware
from kflow_api.plugins.errors import register_error_handlers
from kflow_api.plugins.logging import RequestLoggingMiddleware, configure_logging
from kflow_api.plugins.request_context import RequestContextMiddleware
from kflow_api.plugins.tool_identity import ToolIdentityMiddleware
from kflow_api.routes.account import router as account_router
from kflow_api.routes.admin.router import router as admin_router
from kflow_api.routes.auth import router as auth_router
from kflow_api.routes.branding import router as branding_router
from kflow_api.routes.escalation_actions import router as escalation_actions_router
from kflow_api.routes.payments import router as payments_router
from kflow_api.routes.tools import router as tools_router
from kflow_api.services import contacts as contact_service
from kflow_api.services.api_keys import generate_api_key, list_api_keys
from kflow_api.services.settings import get_workspace_settings
from kflow_api.services.team import ROLE_ADMIN, ROLE_OWNER

logger = logging.getLogger("kflow.api")


def _ensure_sqlite_parent(database_url: str) -> None:
    prefix = "sqlite:///"
    if not database_url.startswith(prefix):
        return
    raw_path = database_url.removeprefix(prefix)
    if not raw_path or raw_path == ":memory:":
        return
    Path(raw_path).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)


def _bootstrap_claim_url(settings: Settings, token: str) -> str:
    return f"{settings.public_url.rstrip('/')}/setup-owner?token={token}"


def _print_claim_box(settings: Settings, token: str) -> None:
    """Rancher-style first-run notice. Printed on every boot while the
    workspace has no Owner — same token every time, it lives in the DB."""
    url = _bootstrap_claim_url(settings, token)
    lines = [
        "",
        "┌──────────────────────────────────────────────────────────────────────────┐",
        "│  KFlow is not set up yet — claim the workspace to become the Owner.      │",
        "│                                                                          │",
        "│  Open this link, pick your email + password, and you're in:              │",
        f"│  {url:<72} │",
        "│                                                                          │",
        "│  The link works until someone claims the workspace. Point the server    │",
        "│  at a different (or deleted) database to start over.                     │",
        "└──────────────────────────────────────────────────────────────────────────┘",
    ]
    logger.info("\n".join(lines))


def _ensure_bootstrap_claim(session_factory, settings: Settings) -> None:
    """First-run bootstrap: no Owner yet -> persist a claim token and print
    its URL. The token lives in the DB, so restarting against the same
    database keeps the same URL; a fresh database gets a fresh token. Once
    an Owner exists the pending row is deleted and this never fires again."""
    with session_factory() as db:
        has_owner = bool(
            db.scalar(select(func.count()).select_from(User).where(User.role == ROLE_OWNER))
        )
        pending = db.get(BootstrapState, 1)
        if has_owner:
            if pending is not None:
                db.delete(pending)
                db.commit()
            return
        if pending is not None:
            _print_claim_box(settings, pending.token)
            return
        token = settings.bootstrap_token.strip() or secrets.token_urlsafe(24)
        db.add(BootstrapState(id=1, token=token))
        db.commit()
        _print_claim_box(settings, token)


def _ensure_owner(session_factory) -> None:
    """Guarantee exactly one Owner exists.

    The owner is the bootstrapped account. Databases created before the role
    ladder may hold the bootstrap user as "Admin" — promote the oldest admin
    once, at boot, so the ladder's invariants hold without a manual migration.
    """
    with session_factory() as db:
        if db.scalar(select(func.count()).select_from(User).where(User.role == ROLE_OWNER)):
            return
        promoted = db.scalar(select(User).where(User.role == ROLE_ADMIN).order_by(User.created_at))
        if promoted is None:
            return
        promoted.role = ROLE_OWNER
        promoted.updated_at = utcnow()
        db.commit()
        logger.info("Promoted %s to Owner (workspaces need exactly one)", promoted.email)


def _ensure_default_organization(session_factory) -> None:
    """Ensure the default organization row exists; all rows link to it until
    an org API exists."""
    with session_factory() as db:
        if db.get(Organization, DEFAULT_ORG_ID) is not None:
            return
        db.add(Organization(id=DEFAULT_ORG_ID, name=DEFAULT_ORG_NAME))
        db.commit()
        logger.info("Seeded the default organization (id=%d)", DEFAULT_ORG_ID)


def _ensure_team_profiles(session_factory) -> None:
    """Every user gets a team profile row (the 1:1 ops profile). Users that
    predate the table — e.g. the bootstrapped owner — get an active profile."""
    with session_factory() as db:
        missing = [user for user in db.scalars(select(User)) if db.get(TeamProfile, user.id) is None]
        if not missing:
            return
        for user in missing:
            db.add(TeamProfile(user_id=user.id, status=TeamProfile.STATUS_ACTIVE))
        db.commit()
        logger.info("Created team profiles for %d existing user(s)", len(missing))


def _bootstrap_settings(session_factory, settings: Settings) -> None:
    """Create the workspace settings row and seed an env-provided Kipps key.
    The DB becomes the source of truth the moment its row exists."""
    with session_factory() as db:
        get_workspace_settings(db, settings)
        if settings.kipps_tool_key and not list_api_keys(db):
            generate_api_key(db, name="Kipps (from environment)", created_by=None)
            logger.info("Seeded the Kipps API key from the KIPPS_TOOL_KEY environment variable")


def _ensure_columns(conn, table: str, columns: dict[str, str]) -> None:
    """Add any missing columns to an existing SQLite table.

    `PRAGMA table_info` returns nothing for a table that does not exist yet —
    in that case `create_all` has already built it from the current models, so
    there is nothing to patch."""
    existing = {row[1] for row in conn.execute(sqlalchemy_text(f"PRAGMA table_info({table})"))}
    if not existing:
        return
    for name, ddl in columns.items():
        if name not in existing:
            conn.execute(sqlalchemy_text(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}"))
    conn.commit()


def _drop_enrollment_contact_course_unique(conn) -> None:
    """SQLite cannot drop a table constraint; rebuild the table when an older
    dev database still enforces one enrollment row per contact+course."""
    row = conn.execute(
        sqlalchemy_text(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='enrollments'"
        )
    ).first()
    if not row or not row[0] or "uq_enrollment_contact_course" not in row[0]:
        return
    conn.execute(sqlalchemy_text("PRAGMA foreign_keys=OFF"))
    conn.execute(
        sqlalchemy_text(
            """
            CREATE TABLE enrollments_new (
                id VARCHAR(36) NOT NULL PRIMARY KEY,
                org_id INTEGER NOT NULL DEFAULT 1 REFERENCES organizations(id),
                contact_id VARCHAR(36) NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
                course_id VARCHAR(36) NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
                batch_id VARCHAR(36) REFERENCES course_batches(id) ON DELETE SET NULL,
                enrolled_at DATETIME NOT NULL,
                status VARCHAR(20) NOT NULL,
                source VARCHAR(20) NOT NULL,
                progress INTEGER NOT NULL DEFAULT 0,
                current_module INTEGER NOT NULL DEFAULT 0,
                last_active_at DATETIME,
                created_at DATETIME NOT NULL,
                updated_at DATETIME NOT NULL
            )
            """
        )
    )
    conn.execute(
        sqlalchemy_text(
            """
            INSERT INTO enrollments_new (
                id, org_id, contact_id, course_id, batch_id, enrolled_at,
                status, source, progress, current_module, last_active_at,
                created_at, updated_at
            )
            SELECT
                id, org_id, contact_id, course_id, batch_id, enrolled_at,
                status, source, progress, current_module, last_active_at,
                created_at, updated_at
            FROM enrollments
            """
        )
    )
    conn.execute(sqlalchemy_text("DROP TABLE enrollments"))
    conn.execute(sqlalchemy_text("ALTER TABLE enrollments_new RENAME TO enrollments"))
    conn.execute(sqlalchemy_text("CREATE INDEX IF NOT EXISTS ix_enrollments_org_id ON enrollments (org_id)"))
    conn.execute(sqlalchemy_text("CREATE INDEX IF NOT EXISTS ix_enrollments_contact_id ON enrollments (contact_id)"))
    conn.execute(sqlalchemy_text("CREATE INDEX IF NOT EXISTS ix_enrollments_course_id ON enrollments (course_id)"))
    conn.execute(sqlalchemy_text("CREATE INDEX IF NOT EXISTS ix_enrollments_batch_id ON enrollments (batch_id)"))
    conn.execute(sqlalchemy_text("PRAGMA foreign_keys=ON"))
    conn.commit()
    logger.info("Migrated enrollments table: removed one-row-per-contact-course constraint")


def _migrate_sqlite(engine) -> None:
    """Tiny pragma-based migrations for dev SQLite databases.

    `create_all` adds missing tables but never missing columns, so existing
    dev databases get patched here at boot. Production gets real migrations
    (Alembic) once the schema settles."""
    if engine.dialect.name != "sqlite":
        return
    with engine.connect() as conn:
        # Demo policy was added after the first course schema; dev databases
        # created before it need the columns backfilled.
        _ensure_columns(
            conn,
            "courses",
            {
                "banner_url": "VARCHAR(500)",
                "banner_data": "BLOB",
                "banner_mime": "VARCHAR(80)",
                "demo_enabled": "BOOLEAN NOT NULL DEFAULT 0",
                "demo_max_per_learner": "INTEGER NOT NULL DEFAULT 1",
                "demo_capacity": "INTEGER NOT NULL DEFAULT 0",
                "demo_meet_url": "VARCHAR(500)",
                "demo_next_session": "DATETIME",
                "last_meet_sync_at": "DATETIME",
            },
        )
        _ensure_columns(conn, "demo_joiners", {"note": "TEXT"})
        # Batch pause timestamp lets schedule progress freeze while paused.
        _ensure_columns(conn, "course_batches", {"paused_at": "DATETIME"})
        # Assets describe what they are for, not just a file name.
        _ensure_columns(conn, "course_assets", {"description": "TEXT"})
        # Repeat asks keep one entry per learner+topic and bump frequency/heat.
        _ensure_columns(
            conn,
            "demand_entries",
            {
                "ask_count": "INTEGER NOT NULL DEFAULT 1",
                "interest_level": "VARCHAR(20) NOT NULL DEFAULT 'casual'",
            },
        )
        _ensure_columns(
            conn,
            "contacts",
            {
                "kipps_contact_id": "VARCHAR(100)",
                "kipps_synced_at": "DATETIME",
            },
        )
        conn.execute(
            sqlalchemy_text(
                "CREATE UNIQUE INDEX IF NOT EXISTS ix_contacts_kipps_contact_id "
                "ON contacts (kipps_contact_id)"
            )
        )
        _ensure_columns(
            conn,
            "orders",
            {
                "paid_amount_minor": "INTEGER",
                "link_regeneration_count": "INTEGER NOT NULL DEFAULT 0",
            },
        )
        _ensure_columns(conn, "team_requests", {"email": "VARCHAR(320)"})
        # Resolving an escalation releases the member's open load.
        _ensure_columns(conn, "escalations", {"resolved_at": "DATETIME"})
        # Launch delivery rows predate request_key idempotency tracking.
        _ensure_columns(
            conn,
            "course_launch_deliveries",
            {"request_key": "VARCHAR(100) NOT NULL DEFAULT ''"},
        )
        # Single-org rows predate organizations; point them at the default org.
        for table in (
            "users",
            "auth_sessions",
            "password_tokens",
            "workspace_settings",
            "api_keys",
            "bootstrap_state",
            "team_profiles",
            "contacts",
            "courses",
            "course_batches",
            "enrollments",
            "attendance",
            "course_syllabus",
            "course_assets",
            "demo_joiners",
            "orders",
            "payment_events",
            "tags",
            "contact_tags",
            "demand_topics",
            "demand_entries",
            "course_launch_deliveries",
            "whatsapp_templates",
            "escalations",
            "team_requests",
        ):
            _ensure_columns(conn, table, {"org_id": "INTEGER NOT NULL DEFAULT 1"})
        _drop_enrollment_contact_course_unique(conn)



def _seed_demand_samples(session_factory) -> None:
    """Development-only sample demand so the radar is populated before the
    first live WhatsApp asks arrive. Goes through `record_demand` so contacts,
    wishlist tags and entry dedupe behave exactly like live Kipps capture."""
    from kflow_api.schemas.demand import ToolDemandRequest
    from kflow_api.services import demand as demand_service

    with session_factory() as db:
        if db.scalar(select(func.count()).select_from(DemandTopic)):
            return
        now = utcnow()
        dev_phone = "+919000000001"
        samples = [
            {
                "topic": "Kubernetes for developers",
                "category": "Tech",
                "format": "Online",
                "budget_max": 12000,
                "status": "detected",
                "entries": [
                    (dev_phone, 6, "Do you have a Kubernetes course? After Go for Backend.", "Online", None, 12000, "warm"),
                    (dev_phone, 1, "Please add me to the Kubernetes waitlist", "Online", None, 12000, "high"),
                    ("+919820011223", 4, "Looking for k8s for backend devs", "Online", None, 10000, "warm"),
                    ("+919812345678", 3, "Any Kubernetes course for devops?", "Online", None, 9000, "casual"),
                    ("+919812345679", 2, "Need k8s training for work", "Online", None, 11000, "warm"),
                    (None, 1, "k8s course?", None, None, None, "casual"),
                ],
            },
            {
                "topic": "Spoken English for interviews",
                "category": "Non-tech",
                "format": "Remote live",
                "budget_max": 4000,
                "status": "considering",
                "entries": [
                    (dev_phone, 5, "Can we get a live spoken English batch?", "Remote live", "Beginner", 3500, "warm"),
                    ("+919820011223", 4, "Need interview English practice", "Remote live", None, 4000, "warm"),
                    ("+919820011223", 1, "Still looking for interview English practice", "Remote live", None, 4000, "warm"),
                    ("+919812345677", 2, "Any spoken English class for interviews?", "Remote live", None, 4000, "high"),
                    ("+919812345678", 1, "Looking for English speaking practice", "Remote live", None, 3500, "casual"),
                ],
            },
            {
                "topic": "Excel & Power BI for finance teams",
                "category": "Non-tech",
                "format": "Online",
                "budget_max": 5000,
                "status": "detected",
                "entries": [
                    ("+919812345678", 3, "Any Excel + Power BI course for accountants?", "Online", None, 5000, "casual"),
                    ("+919812345679", 2, "Need Power BI dashboards for work", "Online", None, 4500, "warm"),
                    ("+919812345676", 1, "Looking for Excel and Power BI for finance reporting", "Online", None, 5000, "high"),
                ],
            },
        ]
        for sample in samples:
            topic = None
            for index, (
                phone,
                days,
                asked,
                mode,
                level,
                budget_max,
                interest,
            ) in enumerate(sample["entries"]):
                stamp = now - timedelta(days=days, hours=index)
                result = demand_service.record_demand(
                    db,
                    ToolDemandRequest(
                        topic=sample["topic"],
                        phone=phone,
                        preferredMode=mode,
                        level=level,
                        budgetMax=budget_max,
                        notes=asked,
                        interestLevel=interest,
                        source="kipps",
                    ),
                    conversation_phone=None,
                    recorded_at=stamp,
                )
                if result.demandId:
                    topic = db.get(DemandTopic, result.demandId)
            if topic is None:
                continue
            topic.category = sample["category"]
            topic.format = sample["format"]
            topic.budget_max = sample["budget_max"]
            topic.status = sample["status"]
            db.commit()
        logger.info("Seeded sample demand topics for development")


def _repair_contacts(session_factory) -> None:
    """Normalize/merge contacts left by older raw-phone writes (idempotent)."""
    with session_factory() as db:
        summary = contact_service.repair_contacts(db)
    if summary.merged or summary.renamed or summary.normalized:
        logger.info(
            "Repaired contacts: merged=%s renamed=%s normalized=%s",
            summary.merged,
            summary.renamed,
            summary.normalized,
        )


def _backfill_demand_tags(session_factory, settings: Settings) -> None:
    """Give existing demand/waitlist entries their wishlist tag (idempotent)."""
    from kflow_api.services.demand import backfill_demand_tags
    from kflow_api.services.tag_sync import push_contact_tags

    with session_factory() as db:
        affected: set[str] = set()
        assigned = backfill_demand_tags(db, affected=affected)
        db.commit()
        for contact_id in sorted(affected):
            push_contact_tags(db, settings, contact_id)
    if assigned:
        logger.info("Backfilled %s demand wishlist tag assignments", assigned)


def _backfill_enrollment_tags(session_factory, settings: Settings) -> None:
    """Reconcile enrollment tags and mirror affected contacts to Kipps."""
    from kflow_api.services.tag_sync import push_contact_tags
    from kflow_api.services.tags import reconcile_enrollment_tags

    with session_factory() as db:
        changed, affected = reconcile_enrollment_tags(db)
        db.commit()
        for contact_id in sorted(affected):
            push_contact_tags(db, settings, contact_id)
    if changed:
        logger.info("Reconciled derived tags for %s enrollments", changed)


def _backfill_order_tags(session_factory, settings: Settings) -> None:
    """Reconcile unpaid-course tags and mirror affected contacts to Kipps."""
    from kflow_api.services.tag_sync import push_contact_tags
    from kflow_api.services.tags import reconcile_order_tags

    with session_factory() as db:
        affected: set[str] = set()
        changed = reconcile_order_tags(db, affected=affected)
        db.commit()
        for contact_id in sorted(affected):
            push_contact_tags(db, settings, contact_id)
    if changed:
        logger.info("Reconciled unpaid tags for %s orders", changed)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    configure_logging(settings.log_level, settings.resolved_log_format)
    _ensure_sqlite_parent(settings.resolved_database_url)

    engine = create_engine_from_url(settings.resolved_database_url)
    session_factory = create_session_factory(engine)

    app = FastAPI(
        title="KFlow API",
        version="0.1.0",
        description="Auth, admin, and Kipps OpenAPI tools for KFlow.",
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
    )
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = session_factory
    # Injected fake transports replace this in tests (see packages/payments).
    app.state.payment_transport = None
    from kflow_api.services.background import configure_background

    configure_background(session_factory, settings)

    if settings.auto_create_tables:
        Base.metadata.create_all(engine)
    _migrate_sqlite(engine)
    _ensure_default_organization(session_factory)
    _ensure_owner(session_factory)
    _ensure_bootstrap_claim(session_factory, settings)
    _ensure_team_profiles(session_factory)
    _bootstrap_settings(session_factory, settings)
    if settings.is_development:
        _seed_demand_samples(session_factory)
    _repair_contacts(session_factory)
    _backfill_demand_tags(session_factory, settings)
    _backfill_enrollment_tags(session_factory, settings)
    _backfill_order_tags(session_factory, settings)

    register_error_handlers(app)

    # Added first => innermost. Request context wraps it, then tool identity,
    # then request logging, then CORS.
    app.add_middleware(AdminAuthMiddleware)
    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(ToolIdentityMiddleware)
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
    app.include_router(escalation_actions_router, prefix="/api/email-actions", tags=["email-actions"])
    app.include_router(payments_router, prefix="/api/payments", tags=["payments"])
    app.include_router(tools_router, prefix="/api/tools", tags=["tools"])

    @app.get("/api/tools/openapi.json", include_in_schema=False)
    def tools_openapi() -> JSONResponse:
        full = app.openapi()
        return JSONResponse({
            **full,
            "info": {
                **full.get("info", {}),
                "title": "KFlow Tools API",
                "description": "OpenAPI schema for Kipps.ai tools.",
            },
            "paths": {
                path: spec
                for path, spec in full.get("paths", {}).items()
                if path.startswith("/api/tools")
            },
        })

    @app.get("/api/tools/docs", include_in_schema=False)
    def tools_docs() -> HTMLResponse:
        return get_swagger_ui_html(
            openapi_url="/api/tools/openapi.json",
            title="KFlow Tools API — Docs",
        )

    @app.get("/health", tags=["system"])
    def health() -> dict[str, object]:
        return {"ok": True, "service": "kflow-api"}

    return app


def get_db_for_scripts(settings: Settings | None = None) -> tuple[Session, object]:
    """Small helper for one-off scripts; returns an open session and engine."""
    settings = settings or Settings()
    _ensure_sqlite_parent(settings.resolved_database_url)
    engine = create_engine_from_url(settings.resolved_database_url)
    Base.metadata.create_all(engine)
    return create_session_factory(engine)(), engine
