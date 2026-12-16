#!/usr/bin/env python3
"""Sync KFlow contacts/tags with the Kipps contact mirror.

Run from anywhere with the API virtualenv:

    apps/api/.venv/bin/python scripts/kipps_contacts_sync.py
    apps/api/.venv/bin/python scripts/kipps_contacts_sync.py --pull-only

Default: pull Kipps contacts into KFlow, then push every local contact and its
local tags back to Kipps (creating missing Kipps contacts/tags). Use
``--pull-only`` to import Kipps contacts without pushing local state.

Reads the same repo-root `.env` as the API (KIPPS_API_TOKEN / KIPPS_API_KEY /
KIPPS). Never prints the token.
"""

from __future__ import annotations

import argparse
import sys

from kflow_api.config import Settings
from kflow_api.services import contact_sync
from kflow_db import create_engine_from_url, create_session_factory
from kflow_kipps_client import KippsError


def _error_summary(exc: Exception) -> str:
    status = getattr(exc, "status_code", None)
    suffix = f" (status {status})" if status is not None else ""
    return f"{type(exc).__name__}{suffix}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--pull-only",
        action="store_true",
        help="Only pull Kipps contacts into KFlow; skip pushing local state back",
    )
    args = parser.parse_args()

    config = Settings()
    if contact_sync.client_for(config) is None:
        print(
            "Kipps mirror is disabled: set KIPPS_API_TOKEN (or KIPPS_API_KEY / KIPPS) "
            "and ensure KIPPS_CONTACT_SYNC_ENABLED is not false.",
            file=sys.stderr,
        )
        return 2

    engine = create_engine_from_url(config.resolved_database_url)
    session_factory = create_session_factory(engine)
    try:
        with session_factory() as db:
            if args.pull_only:
                result = contact_sync.pull_contacts(db, config)
                print(
                    f"Pulled Kipps contacts: created={result.created} "
                    f"updated={result.updated} tags_imported={result.tags_imported}"
                )
            else:
                summary = contact_sync.reconcile(db, config)
                print(
                    f"Reconciled Kipps contacts: "
                    f"pulled_created={summary.pulled.created} "
                    f"pulled_updated={summary.pulled.updated} "
                    f"tags_imported={summary.pulled.tags_imported} "
                    f"pushed={summary.pushed} failed={summary.failed}"
                )
                if summary.failed:
                    return 1
    except KippsError as exc:
        print(f"Kipps sync stopped: {_error_summary(exc)}", file=sys.stderr)
        return 1
    finally:
        engine.dispose()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
