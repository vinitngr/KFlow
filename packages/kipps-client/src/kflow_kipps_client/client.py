"""Outbound Kipps client: config, HTTP transport, errors, request handling."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Mapping, Protocol, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from .endpoints import KippsEndpoints
from .schemas import CredentialTestResponse

M = TypeVar("M", bound=BaseModel)


class KippsError(Exception):
    pass


class KippsConfigError(KippsError):
    pass


class KippsTransportError(KippsError):
    pass


class KippsTimeoutError(KippsTransportError):
    pass


class KippsApiError(KippsError):
    def __init__(self, status_code: int, message: str, body: Any = None) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.message = message
        self.body = body


class KippsResponseError(KippsError):
    pass


@dataclass(frozen=True)
class KippsConfig:
    base_url: str
    api_key: str
    timeout_seconds: float = 10.0
    max_retries: int = 2
    endpoints: KippsEndpoints = field(default_factory=KippsEndpoints)

    def __post_init__(self) -> None:
        if not self.base_url.strip():
            raise KippsConfigError("Kipps base_url is required")
        if not self.api_key.strip():
            raise KippsConfigError("Kipps api_key is required")
        if self.timeout_seconds <= 0:
            raise KippsConfigError("Kipps timeout_seconds must be positive")
        if self.max_retries < 0:
            raise KippsConfigError("Kipps max_retries cannot be negative")


@dataclass(frozen=True)
class HttpResponse:
    status_code: int
    body: Any = None


class HttpTransport(Protocol):
    def request(
        self,
        method: str,
        url: str,
        *,
        params: Mapping[str, Any] | None = None,
        json: Any = None,
        headers: Mapping[str, str] | None = None,
        timeout: float,
    ) -> HttpResponse: ...


class HttpxTransport:
    """Default production transport; tests inject a fake instead."""

    def request(
        self,
        method: str,
        url: str,
        *,
        params: Mapping[str, Any] | None = None,
        json: Any = None,
        headers: Mapping[str, str] | None = None,
        timeout: float,
    ) -> HttpResponse:
        try:
            response = httpx.request(
                method, url, params=params, json=json, headers=dict(headers or {}), timeout=timeout
            )
        except httpx.TimeoutException as exc:
            raise KippsTimeoutError("The Kipps request timed out") from exc
        except httpx.HTTPError as exc:
            raise KippsTransportError("Could not reach Kipps") from exc

        body: Any = None
        if response.content:
            try:
                body = response.json()
            except ValueError:
                body = response.text
        return HttpResponse(status_code=response.status_code, body=body)


class KippsClient:
    def __init__(
        self,
        config: KippsConfig,
        *,
        transport: HttpTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        # Imported here to avoid circular imports with resource modules.
        from .contacts import ContactsResource
        from .messages import MessagesResource

        self._config = config
        self._transport = transport or HttpxTransport()
        self._sleep = sleep
        self.contacts = ContactsResource(self, config.endpoints)
        self.messages = MessagesResource(self, config.endpoints)

    @property
    def config(self) -> KippsConfig:
        return self._config

    def credential_test(self) -> CredentialTestResponse:
        data = self.request("GET", self._config.endpoints.credential_test)
        return self.parse(CredentialTestResponse, data)

    def list_whatsapp_templates(self, *, whatsapp_agent_id: str) -> list[dict[str, Any]]:
        """Fetch WhatsApp templates from Kipps (observed list response)."""
        data = self.request(
            "GET",
            self._config.endpoints.whatsapp_templates,
            params={"whatsapp_agent_id": whatsapp_agent_id},
        )
        if not isinstance(data, list):
            raise KippsResponseError("Unexpected WhatsApp templates response shape")
        return data

    def request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json: Any = None,
    ) -> Any:
        url = f"{self._config.base_url.rstrip('/')}/{path.lstrip('/')}"
        headers = {
            "Authorization": f"Api-Key {self._config.api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        attempts = max(1, self._config.max_retries + 1)
        for attempt in range(attempts):
            try:
                response = self._transport.request(
                    method,
                    url,
                    params=params,
                    json=json,
                    headers=headers,
                    timeout=self._config.timeout_seconds,
                )
            except KippsTransportError:
                if attempt + 1 < attempts:
                    self._sleep(0.25 * (2**attempt))
                    continue
                raise

            if 200 <= response.status_code < 300:
                return response.body
            if response.status_code == 429 or response.status_code >= 500:
                if attempt + 1 < attempts:
                    self._sleep(0.25 * (2**attempt))
                    continue
            raise self._api_error(response)
        raise AssertionError("retry loop exhausted without returning or raising")

    def parse(self, model: type[M], data: Any) -> M:
        try:
            return model.model_validate(data)
        except ValidationError as exc:
            raise KippsResponseError(
                f"Unexpected Kipps response shape ({exc.error_count()} validation errors)"
            ) from exc

    def parse_list(self, model: type[M], data: Any) -> list[M]:
        if not isinstance(data, list):
            raise KippsResponseError("Expected a JSON array from Kipps")
        return [self.parse(model, item) for item in data]

    @staticmethod
    def _api_error(response: HttpResponse) -> KippsApiError:
        message = f"Kipps API request failed with status {response.status_code}"
        body = response.body
        if isinstance(body, dict):
            for key in ("message", "detail", "error"):
                value = body.get(key)
                if isinstance(value, str) and value.strip():
                    message = value.strip()
                    break
        return KippsApiError(response.status_code, message, body)
