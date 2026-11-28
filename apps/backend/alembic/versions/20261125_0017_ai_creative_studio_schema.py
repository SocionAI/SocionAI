"""AI Content Generation & Creative Studio Schema + PostgreSQL RLS

Revision ID: 20261125_0017
Revises: 20261125_0016
Create Date: 2026-11-27 21:06:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "20261125_0017"
down_revision: str | None = "20261125_0016"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

AI_TENANT_RLS_TABLES = (
    "ai_provider_configurations",
    "ai_prompt_templates",
    "ai_prompt_template_versions",
    "ai_brand_voice_profiles",
    "ai_content_folders",
    "ai_content_jobs",
    "ai_generated_contents",
    "ai_content_versions",
    "ai_generated_media_assets",
    "ai_usage_records",
    "ai_audit_logs",
)


def _create_org_created_index(index_name: str, table_name: str) -> None:
    op.create_index(index_name, table_name, ["organization_id", sa.text("created_at DESC")])


def upgrade() -> None:
    # 1. Global AI Providers
    op.create_table(
        "ai_providers",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("provider_key", sa.String(length=64), nullable=False),
        sa.Column("display_name", sa.String(length=120), nullable=False),
        sa.Column("vendor_name", sa.String(length=120), nullable=False),
        sa.Column("adapter_class", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("api_base_url", sa.String(length=500), nullable=False),
        sa.Column("auth_header_name", sa.String(length=80), nullable=False),
        sa.Column("requires_api_key", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("supports_text", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("supports_structured_json", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("supports_image", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("supports_video", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("supports_embeddings", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column(
            "health_status", sa.String(length=32), nullable=False, server_default="UNCONFIGURED"
        ),
        sa.Column("last_health_check_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("default_timeout_seconds", sa.Float(), nullable=False, server_default="20.0"),
        sa.Column("default_priority", sa.Integer(), nullable=False, server_default="100"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("is_sandbox", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("metadata_json", sa.JSON(), nullable=False, server_default="{}"),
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
        sa.UniqueConstraint("provider_key"),
    )
    op.create_index("ix_ai_providers_key", "ai_providers", ["provider_key"])

    # 2. Global AI Models
    op.create_table(
        "ai_models",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("provider_id", sa.Uuid(), nullable=False),
        sa.Column("provider_key", sa.String(length=64), nullable=False),
        sa.Column("model_key", sa.String(length=120), nullable=False),
        sa.Column("display_name", sa.String(length=160), nullable=False),
        sa.Column("modality", sa.String(length=32), nullable=False),
        sa.Column("max_context_tokens", sa.Integer(), nullable=False, server_default="32000"),
        sa.Column("max_output_tokens", sa.Integer(), nullable=False, server_default="4096"),
        sa.Column("supported_aspect_ratios", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("supported_resolutions", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("supports_streaming", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("supports_json_schema", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("input_cost_per_1m_usd", sa.Numeric(precision=12, scale=6), nullable=True),
        sa.Column("output_cost_per_1m_usd", sa.Numeric(precision=12, scale=6), nullable=True),
        sa.Column("unit_cost_usd", sa.Numeric(precision=12, scale=6), nullable=True),
        sa.Column("pricing_verified", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("pricing_source", sa.String(length=255), nullable=True),
        sa.Column("is_default_for_modality", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("metadata_json", sa.JSON(), nullable=False, server_default="{}"),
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
        sa.ForeignKeyConstraint(["provider_id"], ["ai_providers.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("provider_key", "model_key", name="uq_ai_model_provider_key"),
    )
    op.create_index("ix_ai_models_provider_id", "ai_models", ["provider_id"])
    op.create_index("ix_ai_models_provider_key", "ai_models", ["provider_key"])
    op.create_index("ix_ai_models_model_key", "ai_models", ["model_key"])

    # 3. Global AI Model Capabilities
    op.create_table(
        "ai_model_capabilities",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("model_id", sa.Uuid(), nullable=False),
        sa.Column("capability_key", sa.String(length=80), nullable=False),
        sa.Column("is_supported", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("constraints_json", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("notes", sa.String(length=500), nullable=True),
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
        sa.ForeignKeyConstraint(["model_id"], ["ai_models.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("model_id", "capability_key", name="uq_ai_model_capability"),
    )
    op.create_index("ix_ai_model_caps_model_id", "ai_model_capabilities", ["model_id"])
    op.create_index("ix_ai_model_caps_key", "ai_model_capabilities", ["capability_key"])

    # 4. System Default Prompt Templates
    op.create_table(
        "ai_system_prompt_templates",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("template_key", sa.String(length=100), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("system_instructions", sa.Text(), nullable=False),
        sa.Column("user_prompt_template", sa.Text(), nullable=False),
        sa.Column("variables_schema_json", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("output_format", sa.String(length=32), nullable=False, server_default="TEXT"),
        sa.Column("default_temperature", sa.Float(), nullable=False, server_default="0.7"),
        sa.Column("default_max_tokens", sa.Integer(), nullable=False, server_default="1200"),
        sa.Column("recommended_model_key", sa.String(length=120), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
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
        sa.UniqueConstraint("template_key"),
    )
    op.create_index("ix_ai_sys_prompts_cat", "ai_system_prompt_templates", ["category"])

    # ── 11 Tenant-Scoped RLS-Forced Tables ────────────────────────────────────

    # 1. ai_provider_configurations
    op.create_table(
        "ai_provider_configurations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("provider_id", sa.Uuid(), nullable=False),
        sa.Column("provider_key", sa.String(length=64), nullable=False),
        sa.Column("api_key_encrypted", sa.Text(), nullable=True),
        sa.Column("api_key_masked", sa.String(length=64), nullable=True),
        sa.Column("key_version", sa.String(length=20), nullable=True),
        sa.Column("custom_base_url", sa.String(length=500), nullable=True),
        sa.Column("preferred_model_key", sa.String(length=120), nullable=True),
        sa.Column("fallback_priority", sa.Integer(), nullable=False, server_default="100"),
        sa.Column("timeout_seconds", sa.Float(), nullable=False, server_default="20.0"),
        sa.Column("max_retries", sa.Integer(), nullable=False, server_default="2"),
        sa.Column("rate_limit_rpm", sa.Integer(), nullable=False, server_default="60"),
        sa.Column("is_enabled", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("last_tested_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_test_status", sa.String(length=40), nullable=True),
        sa.Column("last_test_message", sa.String(length=500), nullable=True),
        sa.Column("configured_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("metadata_json", sa.JSON(), nullable=False, server_default="{}"),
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
        sa.ForeignKeyConstraint(["provider_id"], ["ai_providers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["configured_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "provider_key", name="uq_ai_provider_cfg_org_key"),
    )
    op.create_index("ix_ai_prov_cfg_org_id", "ai_provider_configurations", ["organization_id"])
    op.create_index("ix_ai_prov_cfg_prov_id", "ai_provider_configurations", ["provider_id"])
    op.create_index(
        "ix_ai_prov_cfg_user_id", "ai_provider_configurations", ["configured_by_user_id"]
    )
    _create_org_created_index("ix_ai_prov_cfg_org_created", "ai_provider_configurations")

    # 2. ai_prompt_templates
    op.create_table(
        "ai_prompt_templates",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=True),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("slug", sa.String(length=160), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("variables_json", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("output_format", sa.String(length=32), nullable=False, server_default="TEXT"),
        sa.Column("active_version_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("is_enabled", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("is_default_override", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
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
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "slug", name="uq_ai_prompt_org_slug"),
    )
    op.create_index("ix_ai_prompt_org_id", "ai_prompt_templates", ["organization_id"])
    op.create_index("ix_ai_prompt_biz_id", "ai_prompt_templates", ["business_id"])
    op.create_index("ix_ai_prompt_cat", "ai_prompt_templates", ["category"])
    op.create_index("ix_ai_prompt_user_id", "ai_prompt_templates", ["created_by_user_id"])
    _create_org_created_index("ix_ai_prompt_org_created", "ai_prompt_templates")

    # 3. ai_prompt_template_versions
    op.create_table(
        "ai_prompt_template_versions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("prompt_template_id", sa.Uuid(), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("system_instructions_encrypted", sa.Text(), nullable=True),
        sa.Column("user_instructions", sa.Text(), nullable=False),
        sa.Column("model_config_json", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("output_format", sa.String(length=32), nullable=False, server_default="TEXT"),
        sa.Column("change_notes", sa.String(length=500), nullable=True),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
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
        sa.ForeignKeyConstraint(
            ["prompt_template_id"], ["ai_prompt_templates.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("prompt_template_id", "version_number", name="uq_ai_prompt_ver_num"),
    )
    op.create_index("ix_ai_prompt_ver_org_id", "ai_prompt_template_versions", ["organization_id"])
    op.create_index(
        "ix_ai_prompt_ver_tpl_id", "ai_prompt_template_versions", ["prompt_template_id"]
    )
    op.create_index(
        "ix_ai_prompt_ver_user_id", "ai_prompt_template_versions", ["created_by_user_id"]
    )
    _create_org_created_index("ix_ai_prompt_ver_org_created", "ai_prompt_template_versions")

    # 4. ai_brand_voice_profiles
    op.create_table(
        "ai_brand_voice_profiles",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column(
            "voice_preset", sa.String(length=40), nullable=False, server_default="PROFESSIONAL"
        ),
        sa.Column("is_default", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("preferred_language", sa.String(length=16), nullable=False, server_default="en"),
        sa.Column("target_audience", sa.Text(), nullable=True),
        sa.Column("communication_style", sa.Text(), nullable=True),
        sa.Column("brand_guidelines_override", sa.Text(), nullable=True),
        sa.Column("approved_terminology_json", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("restricted_terminology_json", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("preferred_ctas_json", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("approved_claims_json", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("custom_instructions", sa.Text(), nullable=True),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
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
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["location_id"], ["business_locations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ai_voice_org_id", "ai_brand_voice_profiles", ["organization_id"])
    op.create_index("ix_ai_voice_biz_id", "ai_brand_voice_profiles", ["business_id"])
    op.create_index("ix_ai_voice_loc_id", "ai_brand_voice_profiles", ["location_id"])
    op.create_index("ix_ai_voice_user_id", "ai_brand_voice_profiles", ["created_by_user_id"])
    _create_org_created_index("ix_ai_voice_org_created", "ai_brand_voice_profiles")

    # 5. ai_content_folders
    op.create_table(
        "ai_content_folders",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=True),
        sa.Column("parent_folder_id", sa.Uuid(), nullable=True),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.String(length=500), nullable=True),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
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
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["parent_folder_id"], ["ai_content_folders.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ai_folder_org_id", "ai_content_folders", ["organization_id"])
    op.create_index("ix_ai_folder_biz_id", "ai_content_folders", ["business_id"])
    op.create_index("ix_ai_folder_parent_id", "ai_content_folders", ["parent_folder_id"])
    op.create_index("ix_ai_folder_user_id", "ai_content_folders", ["created_by_user_id"])
    op.create_index(
        "ix_ai_folder_org_parent", "ai_content_folders", ["organization_id", "parent_folder_id"]
    )
    _create_org_created_index("ix_ai_folder_org_created", "ai_content_folders")

    # 6. ai_content_jobs
    op.create_table(
        "ai_content_jobs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=True),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column("actor_user_id", sa.Uuid(), nullable=True),
        sa.Column("job_type", sa.String(length=48), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="PENDING"),
        sa.Column("provider_key", sa.String(length=64), nullable=True),
        sa.Column("model_key", sa.String(length=120), nullable=True),
        sa.Column("fallback_trail_json", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("request_summary_json", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("result_content_id", sa.Uuid(), nullable=True),
        sa.Column("result_media_id", sa.Uuid(), nullable=True),
        sa.Column("reservation_id", sa.Uuid(), nullable=True),
        sa.Column("celery_task_id", sa.String(length=128), nullable=True),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("sanitized_error", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["location_id"], ["business_locations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["reservation_id"], ["usage_reservations.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "idempotency_key", name="uq_ai_job_org_idemp"),
    )
    op.create_index("ix_ai_job_org_id", "ai_content_jobs", ["organization_id"])
    op.create_index("ix_ai_job_biz_id", "ai_content_jobs", ["business_id"])
    op.create_index("ix_ai_job_loc_id", "ai_content_jobs", ["location_id"])
    op.create_index("ix_ai_job_actor_id", "ai_content_jobs", ["actor_user_id"])
    op.create_index("ix_ai_job_res_id", "ai_content_jobs", ["reservation_id"])
    op.create_index("ix_ai_job_status", "ai_content_jobs", ["status"])
    _create_org_created_index("ix_ai_job_org_created", "ai_content_jobs")

    # 7. ai_generated_contents
    op.create_table(
        "ai_generated_contents",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=True),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column("folder_id", sa.Uuid(), nullable=True),
        sa.Column("job_id", sa.Uuid(), nullable=True),
        sa.Column("prompt_template_id", sa.Uuid(), nullable=True),
        sa.Column("brand_voice_profile_id", sa.Uuid(), nullable=True),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("content_type", sa.String(length=48), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("platform", sa.String(length=64), nullable=False, server_default="general"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="DRAFT"),
        sa.Column("language", sa.String(length=16), nullable=False, server_default="en"),
        sa.Column("tone", sa.String(length=64), nullable=True),
        sa.Column("body_text", sa.Text(), nullable=False),
        sa.Column("headline", sa.String(length=500), nullable=True),
        sa.Column("call_to_action", sa.String(length=300), nullable=True),
        sa.Column("hashtags_json", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("seo_keywords_json", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("seo_meta_title", sa.String(length=200), nullable=True),
        sa.Column("seo_meta_description", sa.String(length=500), nullable=True),
        sa.Column("structured_payload_json", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column(
            "claims_requiring_verification_json", sa.JSON(), nullable=False, server_default="[]"
        ),
        sa.Column("guardrail_warnings_json", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("tags_json", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("is_favorite", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("current_version_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("provider_key", sa.String(length=64), nullable=False),
        sa.Column("model_key", sa.String(length=120), nullable=False),
        sa.Column("is_sandbox_generated", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("human_review_required", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("updated_by_user_id", sa.Uuid(), nullable=True),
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
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["location_id"], ["business_locations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["folder_id"], ["ai_content_folders.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["job_id"], ["ai_content_jobs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["prompt_template_id"], ["ai_prompt_templates.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["brand_voice_profile_id"], ["ai_brand_voice_profiles.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["updated_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ai_content_org_id", "ai_generated_contents", ["organization_id"])
    op.create_index("ix_ai_content_biz_id", "ai_generated_contents", ["business_id"])
    op.create_index("ix_ai_content_loc_id", "ai_generated_contents", ["location_id"])
    op.create_index("ix_ai_content_folder_id", "ai_generated_contents", ["folder_id"])
    op.create_index("ix_ai_content_job_id", "ai_generated_contents", ["job_id"])
    op.create_index("ix_ai_content_tpl_id", "ai_generated_contents", ["prompt_template_id"])
    op.create_index("ix_ai_content_voice_id", "ai_generated_contents", ["brand_voice_profile_id"])
    op.create_index("ix_ai_content_type", "ai_generated_contents", ["content_type"])
    op.create_index("ix_ai_content_cat", "ai_generated_contents", ["category"])
    op.create_index("ix_ai_content_plat", "ai_generated_contents", ["platform"])
    op.create_index("ix_ai_content_cby_id", "ai_generated_contents", ["created_by_user_id"])
    op.create_index("ix_ai_content_uby_id", "ai_generated_contents", ["updated_by_user_id"])
    _create_org_created_index("ix_ai_content_org_created", "ai_generated_contents")

    # 8. ai_content_versions
    op.create_table(
        "ai_content_versions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("content_id", sa.Uuid(), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("edit_action", sa.String(length=48), nullable=False),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("headline", sa.String(length=500), nullable=True),
        sa.Column("body_text", sa.Text(), nullable=False),
        sa.Column("call_to_action", sa.String(length=300), nullable=True),
        sa.Column("hashtags_json", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("seo_keywords_json", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("structured_payload_json", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column(
            "claims_requiring_verification_json", sa.JSON(), nullable=False, server_default="[]"
        ),
        sa.Column("provider_key", sa.String(length=64), nullable=True),
        sa.Column("model_key", sa.String(length=120), nullable=True),
        sa.Column("change_summary", sa.String(length=500), nullable=True),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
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
        sa.ForeignKeyConstraint(["content_id"], ["ai_generated_contents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("content_id", "version_number", name="uq_ai_content_ver_num"),
    )
    op.create_index("ix_ai_content_ver_org_id", "ai_content_versions", ["organization_id"])
    op.create_index("ix_ai_content_ver_cid", "ai_content_versions", ["content_id"])
    op.create_index("ix_ai_content_ver_user_id", "ai_content_versions", ["created_by_user_id"])
    _create_org_created_index("ix_ai_content_ver_org_created", "ai_content_versions")

    # 9. ai_generated_media_assets
    op.create_table(
        "ai_generated_media_assets",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=True),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column("job_id", sa.Uuid(), nullable=True),
        sa.Column("content_id", sa.Uuid(), nullable=True),
        sa.Column("brand_asset_id", sa.Uuid(), nullable=True),
        sa.Column("media_type", sa.String(length=16), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False, server_default="CREATIVE"),
        sa.Column("format_preset", sa.String(length=64), nullable=False),
        sa.Column("aspect_ratio", sa.String(length=20), nullable=False),
        sa.Column("width", sa.Integer(), nullable=False),
        sa.Column("height", sa.Integer(), nullable=False),
        sa.Column("mime_type", sa.String(length=100), nullable=False),
        sa.Column("file_size_bytes", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("storage_key", sa.String(length=512), nullable=False),
        sa.Column("original_prompt", sa.Text(), nullable=False),
        sa.Column("enhanced_prompt", sa.Text(), nullable=True),
        sa.Column("style_preset", sa.String(length=64), nullable=True),
        sa.Column("tags_json", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("provider_key", sa.String(length=64), nullable=False),
        sa.Column("model_key", sa.String(length=120), nullable=False),
        sa.Column("is_sandbox_generated", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("c2pa_provenance_json", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("generation_metadata_json", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="READY"),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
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
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["location_id"], ["business_locations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["job_id"], ["ai_content_jobs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["content_id"], ["ai_generated_contents.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["brand_asset_id"], ["business_brand_assets.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ai_media_org_id", "ai_generated_media_assets", ["organization_id"])
    op.create_index("ix_ai_media_biz_id", "ai_generated_media_assets", ["business_id"])
    op.create_index("ix_ai_media_loc_id", "ai_generated_media_assets", ["location_id"])
    op.create_index("ix_ai_media_job_id", "ai_generated_media_assets", ["job_id"])
    op.create_index("ix_ai_media_content_id", "ai_generated_media_assets", ["content_id"])
    op.create_index("ix_ai_media_brand_asset_id", "ai_generated_media_assets", ["brand_asset_id"])
    op.create_index("ix_ai_media_user_id", "ai_generated_media_assets", ["created_by_user_id"])
    _create_org_created_index("ix_ai_media_org_created", "ai_generated_media_assets")

    # 10. ai_usage_records
    op.create_table(
        "ai_usage_records",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=True),
        sa.Column("actor_user_id", sa.Uuid(), nullable=True),
        sa.Column("job_id", sa.Uuid(), nullable=True),
        sa.Column("reservation_id", sa.Uuid(), nullable=True),
        sa.Column("provider_key", sa.String(length=64), nullable=False),
        sa.Column("model_key", sa.String(length=120), nullable=False),
        sa.Column("operation_type", sa.String(length=64), nullable=False),
        sa.Column("modality", sa.String(length=24), nullable=False),
        sa.Column("prompt_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("completion_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("image_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("video_seconds", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("estimated_cost_usd", sa.Numeric(precision=12, scale=6), nullable=True),
        sa.Column("cost_configured", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="SETTLED"),
        sa.Column("is_sandbox", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("metadata_json", sa.JSON(), nullable=False, server_default="{}"),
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
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["job_id"], ["ai_content_jobs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["reservation_id"], ["usage_reservations.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ai_usage_org_id", "ai_usage_records", ["organization_id"])
    op.create_index("ix_ai_usage_biz_id", "ai_usage_records", ["business_id"])
    op.create_index("ix_ai_usage_user_id", "ai_usage_records", ["actor_user_id"])
    op.create_index("ix_ai_usage_job_id", "ai_usage_records", ["job_id"])
    op.create_index("ix_ai_usage_res_id", "ai_usage_records", ["reservation_id"])
    op.create_index("ix_ai_usage_prov_key", "ai_usage_records", ["provider_key"])
    _create_org_created_index("ix_ai_usage_org_created", "ai_usage_records")

    # 11. ai_audit_logs
    op.create_table(
        "ai_audit_logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=True),
        sa.Column("actor_user_id", sa.Uuid(), nullable=True),
        sa.Column("action", sa.String(length=100), nullable=False),
        sa.Column("resource_type", sa.String(length=64), nullable=False),
        sa.Column("resource_id", sa.String(length=100), nullable=True),
        sa.Column("severity", sa.String(length=20), nullable=False, server_default="INFO"),
        sa.Column("details_json", sa.JSON(), nullable=False, server_default="{}"),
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
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ai_audit_org_id", "ai_audit_logs", ["organization_id"])
    op.create_index("ix_ai_audit_biz_id", "ai_audit_logs", ["business_id"])
    op.create_index("ix_ai_audit_user_id", "ai_audit_logs", ["actor_user_id"])
    op.create_index("ix_ai_audit_action", "ai_audit_logs", ["action"])
    _create_org_created_index("ix_ai_audit_org_created", "ai_audit_logs")

    # Enforce PostgreSQL Row-Level Security across all 11 AI tenant tables
    for table_name in AI_TENANT_RLS_TABLES:
        op.execute(f"ALTER TABLE {table_name} ENABLE ROW LEVEL SECURITY;")
        op.execute(f"ALTER TABLE {table_name} FORCE ROW LEVEL SECURITY;")
        op.execute(
            f"""
            CREATE POLICY tenant_isolation_{table_name} ON {table_name}
            USING (
                organization_id = NULLIF(current_setting('app.current_organization_id', true), '')::uuid
            )
            WITH CHECK (
                organization_id = NULLIF(current_setting('app.current_organization_id', true), '')::uuid
            );
            """
        )


def downgrade() -> None:
    for table_name in reversed(AI_TENANT_RLS_TABLES):
        op.execute(f"DROP POLICY IF EXISTS tenant_isolation_{table_name} ON {table_name};")
        op.execute(f"ALTER TABLE {table_name} NO FORCE ROW LEVEL SECURITY;")
        op.execute(f"ALTER TABLE {table_name} DISABLE ROW LEVEL SECURITY;")

    op.drop_table("ai_audit_logs")
    op.drop_table("ai_usage_records")
    op.drop_table("ai_generated_media_assets")
    op.drop_table("ai_content_versions")
    op.drop_table("ai_generated_contents")
    op.drop_table("ai_content_jobs")
    op.drop_table("ai_content_folders")
    op.drop_table("ai_brand_voice_profiles")
    op.drop_table("ai_prompt_template_versions")
    op.drop_table("ai_prompt_templates")
    op.drop_table("ai_provider_configurations")
    op.drop_table("ai_system_prompt_templates")
    op.drop_table("ai_model_capabilities")
    op.drop_table("ai_models")
    op.drop_table("ai_providers")
