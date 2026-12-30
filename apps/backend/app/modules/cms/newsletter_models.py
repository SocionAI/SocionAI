"""Newsletter subscriber list with explicit consent."""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.common.models import Base


class NewsletterSubscriber(Base):
    __tablename__ = "cms_newsletter_subscribers"

    email: Mapped[str] = mapped_column(String(320), primary_key=True)
    consented: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
