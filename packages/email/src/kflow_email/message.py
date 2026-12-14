from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class EmailMessage:
    """A provider-agnostic email. Adapters map this onto their wire format."""

    to: tuple[str, ...]
    subject: str
    text: str
    html: str | None = None

    def __post_init__(self) -> None:
        if not self.to:
            raise ValueError("EmailMessage needs at least one recipient")
        if not self.subject.strip():
            raise ValueError("EmailMessage needs a subject")
