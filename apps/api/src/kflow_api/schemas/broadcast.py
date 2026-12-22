"""Admin broadcast/template send contracts (KFlow-owned)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class BroadcastTemplateFieldOut(BaseModel):
    key: str
    label: str
    placeholder: str = ""
    required: bool = True
    multiline: bool = False


class BroadcastTemplateOut(BaseModel):
    name: str
    label: str
    description: str = ""
    kind: str = "body"  # body | course_launch
    headerImage: bool = False
    fields: list[BroadcastTemplateFieldOut]


class BroadcastTemplatesOut(BaseModel):
    templates: list[BroadcastTemplateOut]
    variables: list[dict[str, str]]


class BroadcastAudienceIgnoreIn(BaseModel):
    contactIds: list[str] = Field(default_factory=list)
    phones: list[str] = Field(default_factory=list)


class BroadcastAudienceIn(BaseModel):
    mode: Literal["union", "intersect"] = "union"
    tagIds: list[str] = Field(default_factory=list)
    ignore: BroadcastAudienceIgnoreIn = Field(default_factory=BroadcastAudienceIgnoreIn)


class BroadcastMessageIn(BaseModel):
    kind: Literal["template"] = "template"
    templateName: str = Field(min_length=1, max_length=120)
    # Values for template fields. String values may include {{name}}, {{first_name}}, {{last_name}}, {{phone}}.
    templateVariables: dict[str, str] = Field(default_factory=dict)
    enforce24hWindow: bool = False


class BroadcastSendIn(BaseModel):
    audience: BroadcastAudienceIn
    message: BroadcastMessageIn
    idempotencyKey: str = Field(min_length=1, max_length=120)


class BroadcastSendResultOut(BaseModel):
    contactId: str
    phone: str
    name: str = ""
    status: str  # accepted | failed | skipped
    detail: str = ""


class BroadcastSendOut(BaseModel):
    templateName: str
    audienceCount: int
    accepted: int
    failed: int
    skipped: int
    results: list[BroadcastSendResultOut]
