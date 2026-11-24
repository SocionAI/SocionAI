"""Business Profile, Locations, Operating Hours, Catalogue & Brand Schema

Revision ID: 20261125_0004
Revises: 20261125_0003
Create Date: 2026-11-25 01:10:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "20261125_0004"
down_revision: str | None = "20261125_0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. Business Categories
    op.create_table(
        "business_categories",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("slug", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("parent_id", sa.Uuid(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("display_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["parent_id"], ["business_categories.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug", name="uq_business_category_slug"),
    )
    op.create_index("ix_business_categories_slug", "business_categories", ["slug"])
    op.create_index("ix_business_categories_parent_id", "business_categories", ["parent_id"])

    # 2. Business Industries
    op.create_table(
        "business_industries",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("code", sa.String(length=50), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code", name="uq_business_industry_code"),
    )
    op.create_index("ix_business_industries_code", "business_industries", ["code"])

    # 3. Businesses Core Profile
    op.create_table(
        "businesses",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("legal_name", sa.String(length=255), nullable=True),
        sa.Column("slug", sa.String(length=220), nullable=False),
        sa.Column("category_id", sa.Uuid(), nullable=True),
        sa.Column("industry_id", sa.Uuid(), nullable=True),
        sa.Column("website", sa.String(length=500), nullable=True),
        sa.Column("email", sa.String(length=255), nullable=True),
        sa.Column("phone", sa.String(length=50), nullable=True),
        sa.Column("secondary_phone", sa.String(length=50), nullable=True),
        sa.Column("logo_url", sa.String(length=1000), nullable=True),
        sa.Column("cover_image_url", sa.String(length=1000), nullable=True),
        sa.Column("business_type", sa.String(length=100), nullable=True),
        sa.Column("business_size", sa.String(length=50), nullable=True),
        sa.Column("year_established", sa.Integer(), nullable=True),
        sa.Column("registration_number", sa.String(length=100), nullable=True),
        sa.Column("tax_identifier", sa.String(length=100), nullable=True),
        sa.Column("brand_name", sa.String(length=200), nullable=True),
        sa.Column("brand_tagline", sa.String(length=500), nullable=True),
        sa.Column("short_description", sa.String(length=500), nullable=True),
        sa.Column("long_description", sa.Text(), nullable=True),
        sa.Column("target_audience", sa.Text(), nullable=True),
        sa.Column("brand_voice", sa.String(length=100), nullable=True),
        sa.Column("content_language", sa.String(length=10), nullable=False, server_default="en"),
        sa.Column(
            "primary_keywords",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="[]",
        ),
        sa.Column(
            "secondary_keywords",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="[]",
        ),
        sa.Column(
            "marketing_preferences",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column("country", sa.String(length=2), nullable=False, server_default="US"),
        sa.Column("default_language", sa.String(length=10), nullable=False, server_default="en"),
        sa.Column("timezone", sa.String(length=50), nullable=False, server_default="UTC"),
        sa.Column("currency", sa.String(length=3), nullable=False, server_default="USD"),
        sa.Column("date_format", sa.String(length=20), nullable=False, server_default="YYYY-MM-DD"),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="ACTIVE"),
        sa.Column(
            "verification_status",
            sa.String(length=20),
            nullable=False,
            server_default="NOT_SUBMITTED",
        ),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["category_id"], ["business_categories.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["industry_id"], ["business_industries.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_businesses_organization_id", "businesses", ["organization_id"])
    op.create_index("ix_businesses_name", "businesses", ["name"])
    op.create_index("ix_businesses_slug", "businesses", ["slug"])
    op.create_index("ix_businesses_category_id", "businesses", ["category_id"])
    op.create_index("ix_businesses_industry_id", "businesses", ["industry_id"])
    op.create_index("ix_businesses_status", "businesses", ["status"])
    op.create_index("ix_businesses_verification_status", "businesses", ["verification_status"])
    op.create_index("ix_businesses_is_deleted", "businesses", ["is_deleted"])

    # 4. Business Locations / Branches
    op.create_table(
        "business_locations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("code", sa.String(length=50), nullable=True),
        sa.Column(
            "branch_type", sa.String(length=30), nullable=False, server_default="RETAIL_BRANCH"
        ),
        sa.Column("email", sa.String(length=255), nullable=True),
        sa.Column("phone", sa.String(length=50), nullable=True),
        sa.Column("website", sa.String(length=500), nullable=True),
        sa.Column("country", sa.String(length=2), nullable=False, server_default="US"),
        sa.Column("state", sa.String(length=100), nullable=True),
        sa.Column("city", sa.String(length=100), nullable=False),
        sa.Column("postal_code", sa.String(length=30), nullable=True),
        sa.Column("address_line1", sa.String(length=255), nullable=False),
        sa.Column("address_line2", sa.String(length=255), nullable=True),
        sa.Column("landmark", sa.String(length=200), nullable=True),
        sa.Column("latitude", sa.Numeric(precision=10, scale=7), nullable=True),
        sa.Column("longitude", sa.Numeric(precision=10, scale=7), nullable=True),
        sa.Column("google_maps_url", sa.String(length=1000), nullable=True),
        sa.Column("timezone", sa.String(length=50), nullable=False, server_default="UTC"),
        sa.Column("is_primary", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="ACTIVE"),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "latitude IS NULL OR (latitude >= -90.0 AND latitude <= 90.0)",
            name="ck_location_lat_range",
        ),
        sa.CheckConstraint(
            "longitude IS NULL OR (longitude >= -180.0 AND longitude <= 180.0)",
            name="ck_location_lon_range",
        ),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_business_locations_business_id", "business_locations", ["business_id"])
    op.create_index(
        "ix_business_locations_organization_id", "business_locations", ["organization_id"]
    )
    op.create_index("ix_business_locations_status", "business_locations", ["status"])
    op.create_index("ix_business_locations_is_deleted", "business_locations", ["is_deleted"])
    op.create_index("ix_business_locations_geo", "business_locations", ["latitude", "longitude"])

    # 5. Business Operating Hours
    op.create_table(
        "business_operating_hours",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("location_id", sa.Uuid(), nullable=False),
        sa.Column("day_of_week", sa.Integer(), nullable=False),
        sa.Column("period_index", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("open_time", sa.Time(), nullable=True),
        sa.Column("close_time", sa.Time(), nullable=True),
        sa.Column("is_closed", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("is_24_hours", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "day_of_week >= 0 AND day_of_week <= 6", name="ck_operating_day_of_week"
        ),
        sa.ForeignKeyConstraint(["location_id"], ["business_locations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_business_operating_hours_location_id", "business_operating_hours", ["location_id"]
    )

    # 6. Business Special Hours
    op.create_table(
        "business_special_hours",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("location_id", sa.Uuid(), nullable=False),
        sa.Column("specific_date", sa.Date(), nullable=False),
        sa.Column("holiday_name", sa.String(length=100), nullable=True),
        sa.Column("is_closed", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("open_time", sa.Time(), nullable=True),
        sa.Column("close_time", sa.Time(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["location_id"], ["business_locations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_business_special_hours_location_id", "business_special_hours", ["location_id"]
    )
    op.create_index("ix_business_special_hours_date", "business_special_hours", ["specific_date"])

    # 7. Business Product Categories
    op.create_table(
        "business_product_categories",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("display_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_business_product_categories_business_id", "business_product_categories", ["business_id"]
    )

    # 8. Business Product Services Catalogue
    op.create_table(
        "business_product_services",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("category_id", sa.Uuid(), nullable=True),
        sa.Column("item_type", sa.String(length=20), nullable=False, server_default="PRODUCT"),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("sku_code", sa.String(length=100), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("price", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("currency", sa.String(length=3), nullable=False, server_default="USD"),
        sa.Column("image_url", sa.String(length=1000), nullable=True),
        sa.Column(
            "availability_status", sa.String(length=20), nullable=False, server_default="AVAILABLE"
        ),
        sa.Column("display_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["category_id"], ["business_product_categories.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_business_product_services_business_id", "business_product_services", ["business_id"]
    )
    op.create_index(
        "ix_business_product_services_category_id", "business_product_services", ["category_id"]
    )
    op.create_index(
        "ix_business_product_services_is_deleted", "business_product_services", ["is_deleted"]
    )

    # 9. Branch Product Overrides
    op.create_table(
        "branch_product_overrides",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("location_id", sa.Uuid(), nullable=False),
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column("price_override", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("is_available_override", sa.Boolean(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["location_id"], ["business_locations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["product_id"], ["business_product_services.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("location_id", "product_id", name="uq_location_product_override"),
    )
    op.create_index(
        "ix_branch_product_overrides_location_id", "branch_product_overrides", ["location_id"]
    )
    op.create_index(
        "ix_branch_product_overrides_product_id", "branch_product_overrides", ["product_id"]
    )

    # 10. Business Brand Profiles
    op.create_table(
        "business_brand_profiles",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("logo_light_url", sa.String(length=1000), nullable=True),
        sa.Column("logo_dark_url", sa.String(length=1000), nullable=True),
        sa.Column("cover_image_url", sa.String(length=1000), nullable=True),
        sa.Column("primary_color", sa.String(length=30), nullable=True),
        sa.Column("secondary_color", sa.String(length=30), nullable=True),
        sa.Column("accent_color", sa.String(length=30), nullable=True),
        sa.Column("font_family_primary", sa.String(length=100), nullable=True),
        sa.Column("font_family_secondary", sa.String(length=100), nullable=True),
        sa.Column("tagline", sa.String(length=500), nullable=True),
        sa.Column("brand_voice_description", sa.Text(), nullable=True),
        sa.Column("content_guidelines", sa.Text(), nullable=True),
        sa.Column("visual_style", sa.String(length=100), nullable=True),
        sa.Column(
            "ai_generation_preferences",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("business_id", name="uq_business_brand_profiles_business_id"),
    )
    op.create_index(
        "ix_business_brand_profiles_business_id", "business_brand_profiles", ["business_id"]
    )

    # 11. Business Brand Assets
    op.create_table(
        "business_brand_assets",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("asset_type", sa.String(length=20), nullable=False, server_default="IMAGE"),
        sa.Column("asset_name", sa.String(length=200), nullable=False),
        sa.Column("asset_url", sa.String(length=1000), nullable=False),
        sa.Column("file_format", sa.String(length=50), nullable=True),
        sa.Column("file_size_bytes", sa.BigInteger(), nullable=True),
        sa.Column(
            "metadata_json",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_business_brand_assets_business_id", "business_brand_assets", ["business_id"]
    )

    # 12. Business Member Assignments
    op.create_table(
        "business_member_assignments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("role", sa.String(length=30), nullable=False, server_default="VIEWER"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["location_id"], ["business_locations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "business_id", "location_id", "user_id", name="uq_business_location_user_role"
        ),
    )
    op.create_index(
        "ix_business_member_assignments_business_id", "business_member_assignments", ["business_id"]
    )
    op.create_index(
        "ix_business_member_assignments_location_id", "business_member_assignments", ["location_id"]
    )
    op.create_index(
        "ix_business_member_assignments_user_id", "business_member_assignments", ["user_id"]
    )

    # 13. Business Verification Requests
    op.create_table(
        "business_verification_requests",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False, server_default="PENDING"),
        sa.Column("submission_notes", sa.Text(), nullable=True),
        sa.Column(
            "documents", postgresql.JSON(astext_type=sa.Text()), nullable=False, server_default="[]"
        ),
        sa.Column("submitted_by_id", sa.Uuid(), nullable=True),
        sa.Column("reviewed_by_id", sa.Uuid(), nullable=True),
        sa.Column("review_notes", sa.Text(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["submitted_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["reviewed_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_business_verification_requests_business_id",
        "business_verification_requests",
        ["business_id"],
    )
    op.create_index(
        "ix_business_verification_requests_status", "business_verification_requests", ["status"]
    )

    # 14. Business Verification History
    op.create_table(
        "business_verification_history",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("from_status", sa.String(length=30), nullable=False),
        sa.Column("to_status", sa.String(length=30), nullable=False),
        sa.Column("changed_by_id", sa.Uuid(), nullable=True),
        sa.Column("change_reason", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["changed_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_business_verification_history_business_id",
        "business_verification_history",
        ["business_id"],
    )

    # 15. Business Integration Placeholders
    op.create_table(
        "business_integration_placeholders",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column("platform", sa.String(length=50), nullable=False),
        sa.Column("account_identifier", sa.String(length=255), nullable=True),
        sa.Column(
            "connection_status", sa.String(length=30), nullable=False, server_default="DISCONNECTED"
        ),
        sa.Column("sync_status", sa.String(length=30), nullable=False, server_default="IDLE"),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "config_metadata",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["location_id"], ["business_locations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "business_id", "location_id", "platform", name="uq_business_location_platform"
        ),
    )
    op.create_index(
        "ix_business_integration_placeholders_business_id",
        "business_integration_placeholders",
        ["business_id"],
    )
    op.create_index(
        "ix_business_integration_placeholders_location_id",
        "business_integration_placeholders",
        ["location_id"],
    )


def downgrade() -> None:
    op.drop_table("business_integration_placeholders")
    op.drop_table("business_verification_history")
    op.drop_table("business_verification_requests")
    op.drop_table("business_member_assignments")
    op.drop_table("business_brand_assets")
    op.drop_table("business_brand_profiles")
    op.drop_table("branch_product_overrides")
    op.drop_table("business_product_services")
    op.drop_table("business_product_categories")
    op.drop_table("business_special_hours")
    op.drop_table("business_operating_hours")
    op.drop_table("business_locations")
    op.drop_table("businesses")
    op.drop_table("business_industries")
    op.drop_table("business_categories")
