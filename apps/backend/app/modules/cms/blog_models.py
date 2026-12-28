"""Platform-wide blog posts and their text-only revisions."""

from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, Index, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.common.models import Base


class BlogPost(Base):
    """Stable post identity and transaction lock for writes to its revisions."""

    __tablename__ = "cms_blog_posts"

    slug: Mapped[str] = mapped_column(String(80), primary_key=True)


class BlogPostVersion(Base):
    """Content is immutable; published_at is set once by explicit publication."""

    __tablename__ = "cms_blog_post_versions"

    slug: Mapped[str] = mapped_column(
        ForeignKey("cms_blog_posts.slug", ondelete="CASCADE"), primary_key=True
    )
    version: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    summary: Mapped[str] = mapped_column(String(500))
    paragraphs: Mapped[list[str]] = mapped_column(JSON().with_variant(JSONB(), "postgresql"))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        Index(
            "ix_cms_blog_post_versions_publication",
            published_at.desc(),
            slug,
            postgresql_where=published_at.is_not(None),
        ),
    )
