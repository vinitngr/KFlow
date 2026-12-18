"""Compare settings privately; callers persist field names only."""
from copy import deepcopy
from kflow_db import WorkspaceSettings


def settings_snapshot(ws: WorkspaceSettings) -> dict[str, object]:
    return {
        "workspaceName": ws.workspace_name, "supportEmail": ws.support_email,
        "email": (ws.email_provider, ws.email_from_name, ws.email_from_address),
        **deepcopy(ws.extra or {}),
    }
