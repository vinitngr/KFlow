"""Kipps outbound wire models (contacts live-verified; send-template verified)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field, RootModel, model_validator

T = TypeVar("T")


class KippsModel(BaseModel):
    # Ignore additive server fields instead of breaking on them.
    model_config = ConfigDict(extra="ignore")


class CredentialTestResponse(KippsModel):
    message: str


class Page(KippsModel, Generic[T]):
    count: int
    next: str | None = None
    previous: str | None = None
    results: list[T]


class Tag(KippsModel):
    id: str | int
    name: str
    created_at: datetime | None = None
    updated_at: datetime | None = None


class Contact(KippsModel):
    # List/create/update return tags as Tag objects; view-details returns names.
    # Unknown phones on view-details return 200 with `id: null` (verified live).
    id: str | int | None = None
    first_name: str | None = None
    last_name: str | None = None
    phone_number: str | None = None
    email: str | None = None
    tags: list[Tag | str] = Field(default_factory=list)
    custom_fields: dict[str, Any] = Field(default_factory=dict)
    source: str | None = None
    assignee: str | None = None
    assignee_name: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None

    @model_validator(mode="after")
    def _require_known_field(self) -> "Contact":
        # The sparse unknown-phone response still carries known keys with null
        # values; a payload with no known keys at all is an unexpected shape.
        if not self.model_fields_set:
            raise ValueError("unexpected contact payload")
        return self


class ContactCreate(KippsModel):
    phone_number: str = Field(min_length=1)
    first_name: str | None = None
    last_name: str | None = None
    email: str | None = None
    tags: list[str] | None = None
    custom_fields: dict[str, Any] | None = None
    source: str | None = None
    assignee: str | None = None


class ContactUpdate(KippsModel):
    """PATCH body. Live API expects tag NAMES; tags replaces the full array."""

    first_name: str | None = None
    last_name: str | None = None
    phone_number: str | None = None
    email: str | None = None
    tags: list[str] | None = None
    custom_fields: dict[str, Any] | None = None
    source: str | None = None
    assignee: str | None = None


class ContactList(Page[Contact]):
    pass


class TagCreate(KippsModel):
    name: str = Field(min_length=1)


class TagUpdate(KippsModel):
    name: str = Field(min_length=1)


class TemplateSendRequest(KippsModel):
    """Body for POST /integrations/external/whatsapp/send-template/.

    Swagger types `parameters` and `template_components` as strings and omits
    required/optional flags. Optional fields are omitted when unset; structured
    values are allowed for the live agent-endpoint workaround in BUGS.md.
    """

    agent_uuid: str = Field(min_length=1)
    to: str = Field(min_length=1)
    template_name: str = Field(min_length=1)
    parameters: str | dict[str, Any] | None = None
    conversation_id: str | None = None
    template_components: str | list[dict[str, Any]] | None = None


class TemplateSendAgentRequest(TemplateSendRequest):
    """Body for POST /integrations/whatsapp-agent/send-template/."""

    whatsapp_number: str = Field(min_length=1)


class TemplateSendResponse(RootModel[dict[str, str]]):
    """Dynamic key/value response from Kipps; no named fields are documented."""
