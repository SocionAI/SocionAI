"""Subscription contracts for the public newsletter."""

from datetime import datetime
from typing import Literal

from pydantic import ConfigDict, EmailStr, Field

from app.common.schemas import BaseSchema


class NewsletterSubscribeInput(BaseSchema):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    consent: bool = Field(default=False)
    portal_scope: Literal["customer", "partner", "admin"]


class NewsletterSubscribeResult(BaseSchema):
    subscribed: bool
    status: str


class NewsletterUnsubscribeInput(BaseSchema):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=32, max_length=128)
    portal_scope: Literal["customer", "partner", "admin"]


class NewsletterUnsubscribeResult(BaseSchema):
    unsubscribed: bool


class NewsletterSubscriberDTO(BaseSchema):
    portal_scope: Literal["customer", "partner", "admin"]
    email: str
    consented: bool
    subscribed: bool
    consented_at: datetime
    unsubscribed_at: datetime | None = None
    created_at: datetime
    source: str
