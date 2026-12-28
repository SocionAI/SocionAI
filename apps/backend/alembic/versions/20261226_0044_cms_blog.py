"""Add platform-owned CMS blog posts and the publication history.

Revision ID: 20261226_0044
Revises: 20261226_0043
"""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "20261226_0044"
down_revision = "20261226_0043"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # These tables hold global CMS content, not tenant records.
    op.create_table("cms_blog_posts", sa.Column("slug", sa.String(80), primary_key=True))
    op.create_table(
        "cms_blog_post_versions",
        sa.Column(
            "slug",
            sa.String(80),
            sa.ForeignKey("cms_blog_posts.slug", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("version", sa.Integer(), primary_key=True, autoincrement=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("summary", sa.String(500), nullable=False),
        sa.Column("paragraphs", JSONB(), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_cms_blog_post_versions_publication",
        "cms_blog_post_versions",
        [sa.text("published_at DESC"), "slug"],
        postgresql_where=sa.text("published_at IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("ix_cms_blog_post_versions_publication", table_name="cms_blog_post_versions")
    op.drop_table("cms_blog_post_versions")
    op.drop_table("cms_blog_posts")
