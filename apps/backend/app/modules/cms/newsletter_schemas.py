"""Subscription contracts for the public newsletter."""

from pydantic import ConfigDict, EmailStr, Field

from app.common.schemas import BaseSchema


class NewsletterSubscribeInput(BaseSchema):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    consent: bool = Field(default=True)


class NewsletterSubscribeResult(BaseSchema):
    email: str
    subscribed: bool
