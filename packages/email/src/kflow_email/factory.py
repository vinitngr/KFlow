from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from .console import ConsoleSender
from .sender import EmailSender


@dataclass(frozen=True)
class EmailProviderConfig:
    """Everything a sender may need. Credentials come from server env only."""

    provider: str
    from_name: str
    from_address: str
    brevo_api_key: str = ""


class EmailConfigError(Exception):
    """Raised when a provider is unknown or its credentials are missing."""


def _build_console(config: EmailProviderConfig) -> EmailSender:
    return ConsoleSender(config.from_name)


def _build_brevo(config: EmailProviderConfig) -> EmailSender:
    # Imported here so adding/removing the adapter stays a one-file change.
    from .brevo import BrevoSender

    if not config.brevo_api_key:
        raise EmailConfigError("Brevo is not configured: set KFLOW_BREVO_API_KEY on the server")
    return BrevoSender(
        api_key=config.brevo_api_key,
        from_name=config.from_name,
        from_address=config.from_address,
    )


# To add a provider: write an adapter module implementing the EmailSender
# protocol, then add one entry here. Nothing else in KFlow needs to change.
BUILDERS: dict[str, Callable[[EmailProviderConfig], EmailSender]] = {
    "console": _build_console,
    "brevo": _build_brevo,
}


def create_sender(config: EmailProviderConfig) -> EmailSender:
    """Resolve a configured provider name into a ready-to-use sender."""
    builder = BUILDERS.get(config.provider)
    if builder is None:
        raise EmailConfigError(f"Unknown email provider {config.provider!r}")
    return builder(config)


def available_providers(*, brevo_api_key: str) -> list[str]:
    """Providers that can actually send right now, in a stable order."""
    providers = ["console"]
    if brevo_api_key:
        providers.append("brevo")
    return providers
