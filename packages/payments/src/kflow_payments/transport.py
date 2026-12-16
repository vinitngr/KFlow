"""Small injectable HTTP transport so adapter tests never touch the network."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Protocol

import httpx

from .models import PaymentTransportError, PaymentTransportTimeout


@dataclass(frozen=True)
class HttpResponse:
    status_code: int
    body: dict[str, Any]


class HttpTransport(Protocol):
    def post(
        self,
        url: str,
        *,
        json: dict[str, Any],
        headers: Mapping[str, str],
        timeout: float,
    ) -> HttpResponse: ...


class HttpxTransport:
    """Default production transport. Injected fake transports replace this in tests."""

    def __init__(self, client: httpx.Client | None = None) -> None:
        self._client = client

    def post(
        self,
        url: str,
        *,
        json: dict[str, Any],
        headers: Mapping[str, str],
        timeout: float,
    ) -> HttpResponse:
        try:
            if self._client is not None:
                response = self._client.post(url, json=json, headers=dict(headers), timeout=timeout)
            else:
                response = httpx.post(url, json=json, headers=dict(headers), timeout=timeout)
        except httpx.TimeoutException as exc:
            raise PaymentTransportTimeout("The payment gateway timed out") from exc
        except httpx.HTTPError as exc:
            raise PaymentTransportError("Could not reach the payment gateway") from exc

        try:
            body = response.json()
        except ValueError as exc:
            raise PaymentTransportError("The payment gateway returned a non-JSON response") from exc
        if not isinstance(body, dict):
            raise PaymentTransportError("The payment gateway returned an unexpected response")
        return HttpResponse(status_code=response.status_code, body=body)
