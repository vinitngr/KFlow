"""Best-effort post-commit side effects that must not block the API response.

Kipps outbound calls (contact/tag mirroring, template sends) can take several
seconds. Running them inline after a transaction is committed means the agent
can time out even though KFlow already changed the database. This tiny runner
executes those tasks after the response using a fresh session; tests keep the
synchronous path so assertions stay deterministic.
"""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor
from typing import Callable

from sqlalchemy.orm import Session

logger = logging.getLogger("kflow.background")

_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="kflow-bg")
_session_factory = None
_settings = None
_enabled = False


def configure_background(session_factory, settings) -> None:
    global _session_factory, _settings, _enabled
    _session_factory = session_factory
    _settings = settings
    _enabled = settings.env.lower() != "test"


def defer(task: Callable[..., None], *args) -> bool:
    """Queue `task(db, settings, *args)` when background execution is enabled."""
    if not _enabled or _session_factory is None or _settings is None:
        return False

    def runner() -> None:
        try:
            with _session_factory() as db:
                task(db, _settings, *args)
        except Exception:
            logger.exception(
                "Background task failed",
                extra={"task": getattr(task, "__name__", str(task))},
            )

    _executor.submit(runner)
    return True


def dispatch(task: Callable[..., None], db: Session, config, *args) -> None:
    """Run a post-commit side effect in the background, or inline in tests."""
    if defer(task, *args):
        return
    task(db, config, *args)
