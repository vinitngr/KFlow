from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel


class WhatsAppTemplateOut(BaseModel):
    templateId: str
    name: str
    language: str
    status: str
    category: str
    components: list[dict[str, Any]]
    syncedAt: datetime | None = None


class WhatsAppTemplatesOut(BaseModel):
    templates: list[WhatsAppTemplateOut]
    syncedAt: datetime | None = None
    count: int


class WhatsAppTemplatesSyncOut(WhatsAppTemplatesOut):
    synced: int
