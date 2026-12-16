"""Razorpay wire models. Kept in the adapter boundary, never copied to routes."""

from __future__ import annotations

from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class _Entity(BaseModel, Generic[T]):
    model_config = ConfigDict(extra="ignore")
    entity: T


class RazorpayCustomer(BaseModel):
    model_config = ConfigDict(extra="ignore")

    name: str | None = None
    contact: str | None = None
    email: str | None = None


class RazorpayNotify(BaseModel):
    model_config = ConfigDict(extra="ignore")

    sms: bool = False
    email: bool = False


class RazorpayPaymentLinkRequest(BaseModel):
    """Body for POST /v1/payment_links (subunits, e.g. paise for INR)."""

    model_config = ConfigDict(extra="forbid")

    amount: int = Field(gt=0)
    currency: str = Field(min_length=3, max_length=3)
    accept_partial: bool = False
    first_min_partial_amount: int | None = Field(default=None, ge=100)
    expire_by: int | None = None
    reference_id: str = Field(min_length=1, max_length=40)
    description: str = Field(min_length=1, max_length=2048)
    customer: RazorpayCustomer
    notify: RazorpayNotify = Field(default_factory=RazorpayNotify)
    reminder_enable: bool = False
    notes: dict[str, str] = Field(default_factory=dict)


class RazorpayPaymentLinkResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str
    short_url: str
    status: str
    amount: int
    currency: str
    expire_by: int | None = None
    reference_id: str | None = None


class RazorpayErrorDetail(BaseModel):
    model_config = ConfigDict(extra="ignore")

    code: str | None = None
    description: str | None = None


class RazorpayErrorResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    error: RazorpayErrorDetail | None = None


class RazorpayPaymentLinkEntity(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str
    reference_id: str | None = None
    status: str | None = None
    amount: int | None = None
    amount_paid: int | None = None
    currency: str | None = None


class RazorpayPaymentEntity(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str
    status: str | None = None
    amount: int | None = None
    currency: str | None = None
    error_description: str | None = None


class RazorpayWebhookPayload(BaseModel):
    model_config = ConfigDict(extra="ignore")

    payment_link: _Entity[RazorpayPaymentLinkEntity] | None = None
    payment: _Entity[RazorpayPaymentEntity] | None = None


class RazorpayWebhookEvent(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str | None = None
    entity: str | None = None
    event: str
    contains: list[str] = Field(default_factory=list)
    payload: RazorpayWebhookPayload
    created_at: int
