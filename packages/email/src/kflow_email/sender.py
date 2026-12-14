from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable


@dataclass(frozen=True)
class SendResult:
    """Outcome of one send attempt. `delivered` is False for providers that
    only simulate (e.g. the console sender in development)."""

    provider: str
    delivered: bool
    message_id: str | None = None
    detail: str = ""


class EmailSendError(Exception):
    """Raised when a provider rejects or cannot complete a send."""


@runtime_checkable
class EmailSender(Protocol):
    """Anything that can deliver an EmailMessage. New providers implement
    this protocol and register themselves in factory.BUILDERS."""

    provider: str

    async def send(self, message: EmailMessage) -> SendResult: ...
