"""Newsletter subscriber list with explicit consent."""

from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.common.models import Base


class NewsletterSubscriber(Base):
    __tablename__ = "cms_newsletter_subscribers"
    __table_args__ = (
        CheckConstraint(
            "portal_scope IN ('customer', 'partner', 'admin')",
            name="ck_cms_newsletter_subscribers_portal_scope",
        ),
    )

    portal_scope: Mapped[str] = mapped_column(String(20), primary_key=True)
    email: Mapped[str] = mapped_column(String(320), primary_key=True)
    consented: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    consented_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
    subscribed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    unsubscribed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    unsubscribe_token_hash: Mapped[str | None] = mapped_column(
        String(64), nullable=True
    )
    unsubscribe_token_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    source: Mapped[str] = mapped_column(String(80), default="public-footer", nullable=False)
