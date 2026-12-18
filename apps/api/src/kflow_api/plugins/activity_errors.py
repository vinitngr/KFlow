"""Failure activity uses its own transaction after request cleanup."""
import logging
from fastapi import Request
from starlette.concurrency import run_in_threadpool
from kflow_api.services.activity import KIPPS_ACTOR, record_activity

logger = logging.getLogger("kflow")


def _record(request: Request, code: str) -> None:
    route = request.scope.get("route")
    tool = getattr(route, "operation_id", None) or getattr(route, "name", "tool")
    try:
        with request.app.state.session_factory() as db:
            record_activity(db, type="tool.failed", summary=f"Tool failed: {tool}",
                            actor=getattr(request.state, "tool_actor", KIPPS_ACTOR),
                            subject_type="tool", subject_id=tool,
                            coalesce_key=f"{tool}:{code}",
                            meta={"code": code, "requestId": request.state.request_id}, commit=True)
    except Exception:
        # A broken database must not mask the original failure response.
        logger.exception("Could not persist tool failure activity")


async def record_tool_failure(request: Request, code: str) -> None:
    if request.url.path.startswith("/api/tools/") and getattr(request.state, "tool_authenticated", False):
        await run_in_threadpool(_record, request, code)
