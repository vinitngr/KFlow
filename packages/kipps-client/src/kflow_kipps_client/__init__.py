"""Outbound Kipps contacts client."""

from .client import (
    HttpResponse,
    HttpTransport,
    HttpxTransport,
    KippsApiError,
    KippsClient,
    KippsConfig,
    KippsConfigError,
    KippsError,
    KippsResponseError,
    KippsTimeoutError,
    KippsTransportError,
)
from .endpoints import KippsEndpoints
from .schemas import (
    Contact,
    ContactCreate,
    ContactList,
    ContactUpdate,
    Tag,
    TemplateSendAgentRequest,
    TemplateSendRequest,
    TemplateSendResponse,
)

__all__ = [
    "Contact",
    "ContactCreate",
    "ContactList",
    "ContactUpdate",
    "HttpResponse",
    "HttpTransport",
    "HttpxTransport",
    "KippsApiError",
    "KippsClient",
    "KippsConfig",
    "KippsConfigError",
    "KippsEndpoints",
    "KippsError",
    "KippsResponseError",
    "KippsTimeoutError",
    "KippsTransportError",
    "Tag",
    "TemplateSendAgentRequest",
    "TemplateSendRequest",
    "TemplateSendResponse",
]
