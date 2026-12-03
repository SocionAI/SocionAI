"""Advanced AI Creative Studio, Brand Asset Management & Enterprise Design Templates Schema.

Revision ID: 20261203_0028
Revises: 20261203_0027
"""

from sqlalchemy import inspect, text

from alembic import context, op

revision = "20261203_0028"
down_revision = "20261203_0027"
branch_labels = None
depends_on = None


GLOBAL_TABLES = [
    (
        "creative_system_templates",
        """CREATE TABLE creative_system_templates (
            template_key VARCHAR(120) NOT NULL,
            name VARCHAR(180) NOT NULL,
            description TEXT,
            category VARCHAR(48) NOT NULL,
            target_platform VARCHAR(48) NOT NULL DEFAULT 'instagram',
            format_preset VARCHAR(64) NOT NULL DEFAULT 'SQUARE_SOCIAL',
            width INTEGER NOT NULL DEFAULT 1080,
            height INTEGER NOT NULL DEFAULT 1080,
            aspect_ratio VARCHAR(24) NOT NULL DEFAULT '1:1',
            tags_json JSON NOT NULL DEFAULT '[]'::json,
            design_json JSON NOT NULL DEFAULT '{}'::json,
            version INTEGER NOT NULL DEFAULT 1,
            is_active BOOLEAN NOT NULL DEFAULT true,
            created_by_user_id UUID,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            PRIMARY KEY (id),
            CONSTRAINT uq_creative_sys_tpl_key UNIQUE (template_key),
            FOREIGN KEY (created_by_user_id) REFERENCES users (id) ON DELETE SET NULL
        )""",
        [
            "CREATE INDEX ix_creative_system_templates_id ON creative_system_templates (id)",
            "CREATE INDEX ix_creative_system_templates_key ON creative_system_templates (template_key)",
            "CREATE INDEX ix_creative_system_templates_cat ON creative_system_templates (category)",
            "CREATE INDEX ix_creative_system_templates_plat ON creative_system_templates (target_platform)",
            "CREATE INDEX ix_creative_system_templates_uid ON creative_system_templates (created_by_user_id)",
        ],
    ),
]


TENANT_TABLES = [
    (
        "creative_studio_settings",
        """CREATE TABLE creative_studio_settings (
            organization_id UUID NOT NULL,
            max_upload_size_mb INTEGER NOT NULL DEFAULT 25,
            allowed_mime_types_json JSON NOT NULL DEFAULT '[]'::json,
            allowed_template_categories_json JSON NOT NULL DEFAULT '[]'::json,
            require_approval_for_creatives BOOLEAN NOT NULL DEFAULT true,
            require_approval_for_brand_assets BOOLEAN NOT NULL DEFAULT false,
            asset_retention_days INTEGER NOT NULL DEFAULT 730,
            ai_image_generation_enabled BOOLEAN NOT NULL DEFAULT true,
            ai_image_editing_enabled BOOLEAN NOT NULL DEFAULT true,
            default_export_quality INTEGER NOT NULL DEFAULT 90,
            virus_scan_mode VARCHAR(32) NOT NULL DEFAULT 'DISABLED_UNCONFIGURED',
            custom_rules_json JSON NOT NULL DEFAULT '{}'::json,
            updated_by_user_id UUID,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            PRIMARY KEY (id),
            CONSTRAINT uq_creative_settings_org UNIQUE (organization_id),
            FOREIGN KEY (organization_id) REFERENCES organizations (id) ON DELETE CASCADE,
            FOREIGN KEY (updated_by_user_id) REFERENCES users (id) ON DELETE SET NULL
        )""",
        [
            "CREATE INDEX ix_creative_studio_settings_id ON creative_studio_settings (id)",
            "CREATE INDEX ix_creative_studio_settings_org ON creative_studio_settings (organization_id)",
            "CREATE INDEX ix_creative_studio_settings_uid ON creative_studio_settings (updated_by_user_id)",
            "CREATE INDEX ix_creative_settings_org_created ON creative_studio_settings (organization_id, created_at DESC)",
        ],
    ),
    (
        "creative_brand_guidelines",
        """CREATE TABLE creative_brand_guidelines (
            organization_id UUID NOT NULL,
            business_id UUID NOT NULL,
            business_brand_profile_id UUID,
            brand_voice_profile_id UUID,
            brand_name VARCHAR(180) NOT NULL,
            description TEXT,
            is_default BOOLEAN NOT NULL DEFAULT false,
            logo_variants_json JSON NOT NULL DEFAULT '{}'::json,
            color_palette_json JSON NOT NULL DEFAULT '{}'::json,
            typography_json JSON NOT NULL DEFAULT '{}'::json,
            brand_voice VARCHAR(120),
            tone_of_communication VARCHAR(200),
            visual_style VARCHAR(160),
            image_preferences_json JSON NOT NULL DEFAULT '{}'::json,
            logo_placement_rules_json JSON NOT NULL DEFAULT '{}'::json,
            spacing_guidance_json JSON NOT NULL DEFAULT '{}'::json,
            background_preferences_json JSON NOT NULL DEFAULT '{}'::json,
            approved_messaging_json JSON NOT NULL DEFAULT '[]'::json,
            brand_restrictions_json JSON NOT NULL DEFAULT '[]'::json,
            created_by_user_id UUID,
            updated_by_user_id UUID,
            is_deleted BOOLEAN NOT NULL DEFAULT false,
            deleted_at TIMESTAMP WITH TIME ZONE,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            PRIMARY KEY (id),
            FOREIGN KEY (organization_id) REFERENCES organizations (id) ON DELETE CASCADE,
            FOREIGN KEY (business_id) REFERENCES businesses (id) ON DELETE CASCADE,
            FOREIGN KEY (business_brand_profile_id) REFERENCES business_brand_profiles (id) ON DELETE SET NULL,
            FOREIGN KEY (brand_voice_profile_id) REFERENCES ai_brand_voice_profiles (id) ON DELETE SET NULL,
            FOREIGN KEY (created_by_user_id) REFERENCES users (id) ON DELETE SET NULL,
            FOREIGN KEY (updated_by_user_id) REFERENCES users (id) ON DELETE SET NULL
        )""",
        [
            "CREATE INDEX ix_creative_brand_guidelines_id ON creative_brand_guidelines (id)",
            "CREATE INDEX ix_creative_brand_guidelines_org ON creative_brand_guidelines (organization_id)",
            "CREATE INDEX ix_creative_brand_guidelines_biz ON creative_brand_guidelines (business_id)",
            "CREATE INDEX ix_creative_brand_guidelines_bbp ON creative_brand_guidelines (business_brand_profile_id)",
            "CREATE INDEX ix_creative_brand_guidelines_bvp ON creative_brand_guidelines (brand_voice_profile_id)",
            "CREATE INDEX ix_creative_brand_guidelines_cuid ON creative_brand_guidelines (created_by_user_id)",
            "CREATE INDEX ix_creative_brand_guidelines_uuid ON creative_brand_guidelines (updated_by_user_id)",
            "CREATE INDEX ix_creative_brand_guidelines_del ON creative_brand_guidelines (is_deleted)",
            "CREATE INDEX ix_creative_brand_org_created ON creative_brand_guidelines (organization_id, created_at DESC)",
        ],
    ),
    (
        "brand_asset_collections",
        """CREATE TABLE brand_asset_collections (
            organization_id UUID NOT NULL,
            business_id UUID NOT NULL,
            brand_guideline_id UUID,
            parent_collection_id UUID,
            name VARCHAR(160) NOT NULL,
            description VARCHAR(500),
            created_by_user_id UUID,
            is_deleted BOOLEAN NOT NULL DEFAULT false,
            deleted_at TIMESTAMP WITH TIME ZONE,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            PRIMARY KEY (id),
            FOREIGN KEY (organization_id) REFERENCES organizations (id) ON DELETE CASCADE,
            FOREIGN KEY (business_id) REFERENCES businesses (id) ON DELETE CASCADE,
            FOREIGN KEY (brand_guideline_id) REFERENCES creative_brand_guidelines (id) ON DELETE SET NULL,
            FOREIGN KEY (parent_collection_id) REFERENCES brand_asset_collections (id) ON DELETE SET NULL,
            FOREIGN KEY (created_by_user_id) REFERENCES users (id) ON DELETE SET NULL
        )""",
        [
            "CREATE INDEX ix_brand_asset_collections_id ON brand_asset_collections (id)",
            "CREATE INDEX ix_brand_asset_collections_org ON brand_asset_collections (organization_id)",
            "CREATE INDEX ix_brand_asset_collections_biz ON brand_asset_collections (business_id)",
            "CREATE INDEX ix_brand_asset_collections_bg ON brand_asset_collections (brand_guideline_id)",
            "CREATE INDEX ix_brand_asset_collections_par ON brand_asset_collections (parent_collection_id)",
            "CREATE INDEX ix_brand_asset_collections_uid ON brand_asset_collections (created_by_user_id)",
            "CREATE INDEX ix_brand_asset_collections_del ON brand_asset_collections (is_deleted)",
            "CREATE INDEX ix_brand_coll_org_created ON brand_asset_collections (organization_id, created_at DESC)",
        ],
    ),
    (
        "creative_brand_assets",
        """CREATE TABLE creative_brand_assets (
            organization_id UUID NOT NULL,
            business_id UUID NOT NULL,
            brand_guideline_id UUID,
            collection_id UUID,
            legacy_business_brand_asset_id UUID,
            name VARCHAR(200) NOT NULL,
            description TEXT,
            category VARCHAR(48) NOT NULL DEFAULT 'OTHER',
            file_type VARCHAR(32) NOT NULL,
            mime_type VARCHAR(128) NOT NULL,
            width INTEGER,
            height INTEGER,
            file_size_bytes BIGINT NOT NULL DEFAULT 0,
            sha256_checksum VARCHAR(128),
            storage_key VARCHAR(512) NOT NULL,
            thumbnail_storage_key VARCHAR(512),
            optimized_variants_json JSON NOT NULL DEFAULT '{}'::json,
            tags_json JSON NOT NULL DEFAULT '[]'::json,
            current_version_number INTEGER NOT NULL DEFAULT 1,
            approval_status VARCHAR(32) NOT NULL DEFAULT 'DRAFT',
            active_approval_instance_id UUID,
            approved_version_number INTEGER,
            virus_scan_status VARCHAR(32) NOT NULL DEFAULT 'SCAN_SKIPPED_UNCONFIGURED',
            usage_count INTEGER NOT NULL DEFAULT 0,
            is_archived BOOLEAN NOT NULL DEFAULT false,
            archived_at TIMESTAMP WITH TIME ZONE,
            uploaded_by_user_id UUID,
            is_deleted BOOLEAN NOT NULL DEFAULT false,
            deleted_at TIMESTAMP WITH TIME ZONE,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            PRIMARY KEY (id),
            FOREIGN KEY (organization_id) REFERENCES organizations (id) ON DELETE CASCADE,
            FOREIGN KEY (business_id) REFERENCES businesses (id) ON DELETE CASCADE,
            FOREIGN KEY (brand_guideline_id) REFERENCES creative_brand_guidelines (id) ON DELETE SET NULL,
            FOREIGN KEY (collection_id) REFERENCES brand_asset_collections (id) ON DELETE SET NULL,
            FOREIGN KEY (legacy_business_brand_asset_id) REFERENCES business_brand_assets (id) ON DELETE SET NULL,
            FOREIGN KEY (active_approval_instance_id) REFERENCES approval_instances (id) ON DELETE SET NULL,
            FOREIGN KEY (uploaded_by_user_id) REFERENCES users (id) ON DELETE SET NULL
        )""",
        [
            "CREATE INDEX ix_creative_brand_assets_id ON creative_brand_assets (id)",
            "CREATE INDEX ix_creative_brand_assets_org ON creative_brand_assets (organization_id)",
            "CREATE INDEX ix_creative_brand_assets_biz ON creative_brand_assets (business_id)",
            "CREATE INDEX ix_creative_brand_assets_bg ON creative_brand_assets (brand_guideline_id)",
            "CREATE INDEX ix_creative_brand_assets_coll ON creative_brand_assets (collection_id)",
            "CREATE INDEX ix_creative_brand_assets_leg ON creative_brand_assets (legacy_business_brand_asset_id)",
            "CREATE INDEX ix_creative_brand_assets_cat ON creative_brand_assets (category)",
            "CREATE INDEX ix_creative_brand_assets_app ON creative_brand_assets (approval_status)",
            "CREATE INDEX ix_creative_brand_assets_aai ON creative_brand_assets (active_approval_instance_id)",
            "CREATE INDEX ix_creative_brand_assets_arch ON creative_brand_assets (is_archived)",
            "CREATE INDEX ix_creative_brand_assets_uid ON creative_brand_assets (uploaded_by_user_id)",
            "CREATE INDEX ix_creative_brand_assets_del ON creative_brand_assets (is_deleted)",
            "CREATE INDEX ix_cbrand_asset_org_created ON creative_brand_assets (organization_id, created_at DESC)",
            "CREATE INDEX ix_cbrand_asset_org_sha ON creative_brand_assets (organization_id, sha256_checksum)",
        ],
    ),
    (
        "creative_brand_asset_versions",
        """CREATE TABLE creative_brand_asset_versions (
            organization_id UUID NOT NULL,
            brand_asset_id UUID NOT NULL,
            version_number INTEGER NOT NULL,
            file_type VARCHAR(32) NOT NULL,
            mime_type VARCHAR(128) NOT NULL,
            width INTEGER,
            height INTEGER,
            file_size_bytes BIGINT NOT NULL DEFAULT 0,
            sha256_checksum VARCHAR(128),
            storage_key VARCHAR(512) NOT NULL,
            thumbnail_storage_key VARCHAR(512),
            change_notes VARCHAR(500),
            uploaded_by_user_id UUID,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            PRIMARY KEY (id),
            CONSTRAINT uq_cbrand_asset_ver UNIQUE (brand_asset_id, version_number),
            FOREIGN KEY (organization_id) REFERENCES organizations (id) ON DELETE CASCADE,
            FOREIGN KEY (brand_asset_id) REFERENCES creative_brand_assets (id) ON DELETE CASCADE,
            FOREIGN KEY (uploaded_by_user_id) REFERENCES users (id) ON DELETE SET NULL
        )""",
        [
            "CREATE INDEX ix_creative_brand_asset_versions_id ON creative_brand_asset_versions (id)",
            "CREATE INDEX ix_creative_brand_asset_versions_org ON creative_brand_asset_versions (organization_id)",
            "CREATE INDEX ix_creative_brand_asset_versions_aid ON creative_brand_asset_versions (brand_asset_id)",
            "CREATE INDEX ix_creative_brand_asset_versions_uid ON creative_brand_asset_versions (uploaded_by_user_id)",
            "CREATE INDEX ix_cbrand_asset_ver_org_created ON creative_brand_asset_versions (organization_id, created_at DESC)",
        ],
    ),
    (
        "creative_design_templates",
        """CREATE TABLE creative_design_templates (
            organization_id UUID NOT NULL,
            business_id UUID,
            brand_guideline_id UUID,
            source_system_template_id UUID,
            source_template_id UUID,
            name VARCHAR(180) NOT NULL,
            description TEXT,
            category VARCHAR(48) NOT NULL DEFAULT 'SOCIAL_POST',
            target_platform VARCHAR(48) NOT NULL DEFAULT 'instagram',
            format_preset VARCHAR(64) NOT NULL DEFAULT 'SQUARE_SOCIAL',
            width INTEGER NOT NULL DEFAULT 1080,
            height INTEGER NOT NULL DEFAULT 1080,
            aspect_ratio VARCHAR(24) NOT NULL DEFAULT '1:1',
            tags_json JSON NOT NULL DEFAULT '[]'::json,
            design_json JSON NOT NULL DEFAULT '{}'::json,
            thumbnail_storage_key VARCHAR(512),
            is_favorite BOOLEAN NOT NULL DEFAULT false,
            current_version_number INTEGER NOT NULL DEFAULT 1,
            approval_status VARCHAR(32) NOT NULL DEFAULT 'DRAFT',
            active_approval_instance_id UUID,
            approved_version_number INTEGER,
            created_by_user_id UUID,
            is_deleted BOOLEAN NOT NULL DEFAULT false,
            deleted_at TIMESTAMP WITH TIME ZONE,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            PRIMARY KEY (id),
            FOREIGN KEY (organization_id) REFERENCES organizations (id) ON DELETE CASCADE,
            FOREIGN KEY (business_id) REFERENCES businesses (id) ON DELETE SET NULL,
            FOREIGN KEY (brand_guideline_id) REFERENCES creative_brand_guidelines (id) ON DELETE SET NULL,
            FOREIGN KEY (source_system_template_id) REFERENCES creative_system_templates (id) ON DELETE SET NULL,
            FOREIGN KEY (source_template_id) REFERENCES creative_design_templates (id) ON DELETE SET NULL,
            FOREIGN KEY (active_approval_instance_id) REFERENCES approval_instances (id) ON DELETE SET NULL,
            FOREIGN KEY (created_by_user_id) REFERENCES users (id) ON DELETE SET NULL
        )""",
        [
            "CREATE INDEX ix_creative_design_templates_id ON creative_design_templates (id)",
            "CREATE INDEX ix_creative_design_templates_org ON creative_design_templates (organization_id)",
            "CREATE INDEX ix_creative_design_templates_biz ON creative_design_templates (business_id)",
            "CREATE INDEX ix_creative_design_templates_bg ON creative_design_templates (brand_guideline_id)",
            "CREATE INDEX ix_creative_design_templates_sys ON creative_design_templates (source_system_template_id)",
            "CREATE INDEX ix_creative_design_templates_src ON creative_design_templates (source_template_id)",
            "CREATE INDEX ix_creative_design_templates_cat ON creative_design_templates (category)",
            "CREATE INDEX ix_creative_design_templates_plat ON creative_design_templates (target_platform)",
            "CREATE INDEX ix_creative_design_templates_app ON creative_design_templates (approval_status)",
            "CREATE INDEX ix_creative_design_templates_aai ON creative_design_templates (active_approval_instance_id)",
            "CREATE INDEX ix_creative_design_templates_uid ON creative_design_templates (created_by_user_id)",
            "CREATE INDEX ix_creative_design_templates_del ON creative_design_templates (is_deleted)",
            "CREATE INDEX ix_cdesign_tpl_org_created ON creative_design_templates (organization_id, created_at DESC)",
        ],
    ),
    (
        "creative_design_template_versions",
        """CREATE TABLE creative_design_template_versions (
            organization_id UUID NOT NULL,
            template_id UUID NOT NULL,
            version_number INTEGER NOT NULL,
            design_json JSON NOT NULL DEFAULT '{}'::json,
            change_notes VARCHAR(500),
            created_by_user_id UUID,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            PRIMARY KEY (id),
            CONSTRAINT uq_cdesign_tpl_ver UNIQUE (template_id, version_number),
            FOREIGN KEY (organization_id) REFERENCES organizations (id) ON DELETE CASCADE,
            FOREIGN KEY (template_id) REFERENCES creative_design_templates (id) ON DELETE CASCADE,
            FOREIGN KEY (created_by_user_id) REFERENCES users (id) ON DELETE SET NULL
        )""",
        [
            "CREATE INDEX ix_creative_design_template_versions_id ON creative_design_template_versions (id)",
            "CREATE INDEX ix_creative_design_template_versions_org ON creative_design_template_versions (organization_id)",
            "CREATE INDEX ix_creative_design_template_versions_tid ON creative_design_template_versions (template_id)",
            "CREATE INDEX ix_creative_design_template_versions_uid ON creative_design_template_versions (created_by_user_id)",
            "CREATE INDEX ix_cdesign_tpl_ver_org_created ON creative_design_template_versions (organization_id, created_at DESC)",
        ],
    ),
    (
        "creative_projects",
        """CREATE TABLE creative_projects (
            organization_id UUID NOT NULL,
            business_id UUID NOT NULL,
            location_id UUID,
            brand_guideline_id UUID,
            campaign_id UUID,
            name VARCHAR(200) NOT NULL,
            description TEXT,
            objective VARCHAR(120),
            status VARCHAR(32) NOT NULL DEFAULT 'ACTIVE',
            tags_json JSON NOT NULL DEFAULT '[]'::json,
            created_by_user_id UUID,
            is_deleted BOOLEAN NOT NULL DEFAULT false,
            deleted_at TIMESTAMP WITH TIME ZONE,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            PRIMARY KEY (id),
            FOREIGN KEY (organization_id) REFERENCES organizations (id) ON DELETE CASCADE,
            FOREIGN KEY (business_id) REFERENCES businesses (id) ON DELETE CASCADE,
            FOREIGN KEY (location_id) REFERENCES business_locations (id) ON DELETE SET NULL,
            FOREIGN KEY (brand_guideline_id) REFERENCES creative_brand_guidelines (id) ON DELETE SET NULL,
            FOREIGN KEY (campaign_id) REFERENCES campaigns (id) ON DELETE SET NULL,
            FOREIGN KEY (created_by_user_id) REFERENCES users (id) ON DELETE SET NULL
        )""",
        [
            "CREATE INDEX ix_creative_projects_id ON creative_projects (id)",
            "CREATE INDEX ix_creative_projects_org ON creative_projects (organization_id)",
            "CREATE INDEX ix_creative_projects_biz ON creative_projects (business_id)",
            "CREATE INDEX ix_creative_projects_loc ON creative_projects (location_id)",
            "CREATE INDEX ix_creative_projects_bg ON creative_projects (brand_guideline_id)",
            "CREATE INDEX ix_creative_projects_camp ON creative_projects (campaign_id)",
            "CREATE INDEX ix_creative_projects_stat ON creative_projects (status)",
            "CREATE INDEX ix_creative_projects_uid ON creative_projects (created_by_user_id)",
            "CREATE INDEX ix_creative_projects_del ON creative_projects (is_deleted)",
            "CREATE INDEX ix_cproject_org_created ON creative_projects (organization_id, created_at DESC)",
        ],
    ),
    (
        "creative_documents",
        """CREATE TABLE creative_documents (
            organization_id UUID NOT NULL,
            project_id UUID,
            business_id UUID NOT NULL,
            location_id UUID,
            brand_guideline_id UUID,
            template_id UUID,
            system_template_id UUID,
            parent_document_id UUID,
            ai_content_id UUID,
            ai_media_asset_id UUID,
            title VARCHAR(240) NOT NULL,
            category VARCHAR(48) NOT NULL DEFAULT 'SOCIAL_MEDIA_CREATIVE',
            target_platform VARCHAR(48) NOT NULL DEFAULT 'instagram',
            format_preset VARCHAR(64) NOT NULL DEFAULT 'SQUARE_SOCIAL',
            width INTEGER NOT NULL DEFAULT 1080,
            height INTEGER NOT NULL DEFAULT 1080,
            aspect_ratio VARCHAR(24) NOT NULL DEFAULT '1:1',
            canvas_json JSON NOT NULL DEFAULT '{}'::json,
            preview_storage_key VARCHAR(512),
            tags_json JSON NOT NULL DEFAULT '[]'::json,
            needs_manual_review BOOLEAN NOT NULL DEFAULT false,
            adaptation_warnings_json JSON NOT NULL DEFAULT '[]'::json,
            status VARCHAR(32) NOT NULL DEFAULT 'DRAFT',
            approval_status VARCHAR(32) NOT NULL DEFAULT 'DRAFT',
            active_approval_instance_id UUID,
            approved_version_number INTEGER,
            current_version_number INTEGER NOT NULL DEFAULT 1,
            created_by_user_id UUID,
            updated_by_user_id UUID,
            is_deleted BOOLEAN NOT NULL DEFAULT false,
            deleted_at TIMESTAMP WITH TIME ZONE,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            PRIMARY KEY (id),
            FOREIGN KEY (organization_id) REFERENCES organizations (id) ON DELETE CASCADE,
            FOREIGN KEY (project_id) REFERENCES creative_projects (id) ON DELETE SET NULL,
            FOREIGN KEY (business_id) REFERENCES businesses (id) ON DELETE CASCADE,
            FOREIGN KEY (location_id) REFERENCES business_locations (id) ON DELETE SET NULL,
            FOREIGN KEY (brand_guideline_id) REFERENCES creative_brand_guidelines (id) ON DELETE SET NULL,
            FOREIGN KEY (template_id) REFERENCES creative_design_templates (id) ON DELETE SET NULL,
            FOREIGN KEY (system_template_id) REFERENCES creative_system_templates (id) ON DELETE SET NULL,
            FOREIGN KEY (parent_document_id) REFERENCES creative_documents (id) ON DELETE SET NULL,
            FOREIGN KEY (ai_content_id) REFERENCES ai_generated_contents (id) ON DELETE SET NULL,
            FOREIGN KEY (ai_media_asset_id) REFERENCES ai_generated_media_assets (id) ON DELETE SET NULL,
            FOREIGN KEY (active_approval_instance_id) REFERENCES approval_instances (id) ON DELETE SET NULL,
            FOREIGN KEY (created_by_user_id) REFERENCES users (id) ON DELETE SET NULL,
            FOREIGN KEY (updated_by_user_id) REFERENCES users (id) ON DELETE SET NULL
        )""",
        [
            "CREATE INDEX ix_creative_documents_id ON creative_documents (id)",
            "CREATE INDEX ix_creative_documents_org ON creative_documents (organization_id)",
            "CREATE INDEX ix_creative_documents_proj ON creative_documents (project_id)",
            "CREATE INDEX ix_creative_documents_biz ON creative_documents (business_id)",
            "CREATE INDEX ix_creative_documents_loc ON creative_documents (location_id)",
            "CREATE INDEX ix_creative_documents_bg ON creative_documents (brand_guideline_id)",
            "CREATE INDEX ix_creative_documents_tpl ON creative_documents (template_id)",
            "CREATE INDEX ix_creative_documents_stpl ON creative_documents (system_template_id)",
            "CREATE INDEX ix_creative_documents_par ON creative_documents (parent_document_id)",
            "CREATE INDEX ix_creative_documents_aic ON creative_documents (ai_content_id)",
            "CREATE INDEX ix_creative_documents_aim ON creative_documents (ai_media_asset_id)",
            "CREATE INDEX ix_creative_documents_cat ON creative_documents (category)",
            "CREATE INDEX ix_creative_documents_plat ON creative_documents (target_platform)",
            "CREATE INDEX ix_creative_documents_stat ON creative_documents (status)",
            "CREATE INDEX ix_creative_documents_app ON creative_documents (approval_status)",
            "CREATE INDEX ix_creative_documents_aai ON creative_documents (active_approval_instance_id)",
            "CREATE INDEX ix_creative_documents_cuid ON creative_documents (created_by_user_id)",
            "CREATE INDEX ix_creative_documents_uuid ON creative_documents (updated_by_user_id)",
            "CREATE INDEX ix_creative_documents_del ON creative_documents (is_deleted)",
            "CREATE INDEX ix_cdoc_org_created ON creative_documents (organization_id, created_at DESC)",
        ],
    ),
    (
        "creative_document_versions",
        """CREATE TABLE creative_document_versions (
            organization_id UUID NOT NULL,
            creative_document_id UUID NOT NULL,
            version_number INTEGER NOT NULL,
            width INTEGER NOT NULL,
            height INTEGER NOT NULL,
            canvas_json JSON NOT NULL DEFAULT '{}'::json,
            change_summary VARCHAR(500),
            created_by_user_id UUID,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            PRIMARY KEY (id),
            CONSTRAINT uq_cdoc_ver UNIQUE (creative_document_id, version_number),
            FOREIGN KEY (organization_id) REFERENCES organizations (id) ON DELETE CASCADE,
            FOREIGN KEY (creative_document_id) REFERENCES creative_documents (id) ON DELETE CASCADE,
            FOREIGN KEY (created_by_user_id) REFERENCES users (id) ON DELETE SET NULL
        )""",
        [
            "CREATE INDEX ix_creative_document_versions_id ON creative_document_versions (id)",
            "CREATE INDEX ix_creative_document_versions_org ON creative_document_versions (organization_id)",
            "CREATE INDEX ix_creative_document_versions_did ON creative_document_versions (creative_document_id)",
            "CREATE INDEX ix_creative_document_versions_uid ON creative_document_versions (created_by_user_id)",
            "CREATE INDEX ix_cdoc_ver_org_created ON creative_document_versions (organization_id, created_at DESC)",
        ],
    ),
    (
        "creative_exports",
        """CREATE TABLE creative_exports (
            organization_id UUID NOT NULL,
            business_id UUID NOT NULL,
            creative_document_id UUID NOT NULL,
            document_version_number INTEGER NOT NULL,
            export_format VARCHAR(16) NOT NULL,
            width INTEGER NOT NULL,
            height INTEGER NOT NULL,
            transparent_background BOOLEAN NOT NULL DEFAULT false,
            quality INTEGER NOT NULL DEFAULT 90,
            file_size_bytes BIGINT NOT NULL DEFAULT 0,
            sha256_checksum VARCHAR(128),
            storage_key VARCHAR(512) NOT NULL,
            status VARCHAR(24) NOT NULL DEFAULT 'READY',
            publishing_media_asset_id UUID,
            idempotency_key VARCHAR(128),
            exported_by_user_id UUID,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            PRIMARY KEY (id),
            FOREIGN KEY (organization_id) REFERENCES organizations (id) ON DELETE CASCADE,
            FOREIGN KEY (business_id) REFERENCES businesses (id) ON DELETE CASCADE,
            FOREIGN KEY (creative_document_id) REFERENCES creative_documents (id) ON DELETE CASCADE,
            FOREIGN KEY (publishing_media_asset_id) REFERENCES publishing_media_assets (id) ON DELETE SET NULL,
            FOREIGN KEY (exported_by_user_id) REFERENCES users (id) ON DELETE SET NULL
        )""",
        [
            "CREATE INDEX ix_creative_exports_id ON creative_exports (id)",
            "CREATE INDEX ix_creative_exports_org ON creative_exports (organization_id)",
            "CREATE INDEX ix_creative_exports_biz ON creative_exports (business_id)",
            "CREATE INDEX ix_creative_exports_doc ON creative_exports (creative_document_id)",
            "CREATE INDEX ix_creative_exports_fmt ON creative_exports (export_format)",
            "CREATE INDEX ix_creative_exports_pma ON creative_exports (publishing_media_asset_id)",
            "CREATE INDEX ix_creative_exports_idemp ON creative_exports (idempotency_key)",
            "CREATE INDEX ix_creative_exports_uid ON creative_exports (exported_by_user_id)",
            "CREATE INDEX ix_cexport_org_created ON creative_exports (organization_id, created_at DESC)",
        ],
    ),
    (
        "creative_asset_usages",
        """CREATE TABLE creative_asset_usages (
            organization_id UUID NOT NULL,
            business_id UUID NOT NULL,
            brand_asset_id UUID,
            creative_document_id UUID,
            creative_export_id UUID,
            usage_target_type VARCHAR(48) NOT NULL,
            usage_target_id UUID NOT NULL,
            usage_label VARCHAR(240),
            platform VARCHAR(48),
            created_by_user_id UUID,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            PRIMARY KEY (id),
            FOREIGN KEY (organization_id) REFERENCES organizations (id) ON DELETE CASCADE,
            FOREIGN KEY (business_id) REFERENCES businesses (id) ON DELETE CASCADE,
            FOREIGN KEY (brand_asset_id) REFERENCES creative_brand_assets (id) ON DELETE CASCADE,
            FOREIGN KEY (creative_document_id) REFERENCES creative_documents (id) ON DELETE CASCADE,
            FOREIGN KEY (creative_export_id) REFERENCES creative_exports (id) ON DELETE SET NULL,
            FOREIGN KEY (created_by_user_id) REFERENCES users (id) ON DELETE SET NULL
        )""",
        [
            "CREATE INDEX ix_creative_asset_usages_id ON creative_asset_usages (id)",
            "CREATE INDEX ix_creative_asset_usages_org ON creative_asset_usages (organization_id)",
            "CREATE INDEX ix_creative_asset_usages_biz ON creative_asset_usages (business_id)",
            "CREATE INDEX ix_creative_asset_usages_ba ON creative_asset_usages (brand_asset_id)",
            "CREATE INDEX ix_creative_asset_usages_doc ON creative_asset_usages (creative_document_id)",
            "CREATE INDEX ix_creative_asset_usages_exp ON creative_asset_usages (creative_export_id)",
            "CREATE INDEX ix_creative_asset_usages_tt ON creative_asset_usages (usage_target_type)",
            "CREATE INDEX ix_creative_asset_usages_tid ON creative_asset_usages (usage_target_id)",
            "CREATE INDEX ix_creative_asset_usages_uid ON creative_asset_usages (created_by_user_id)",
            "CREATE INDEX ix_cusage_org_created ON creative_asset_usages (organization_id, created_at DESC)",
            "CREATE INDEX ix_cusage_target ON creative_asset_usages (organization_id, usage_target_type, usage_target_id)",
        ],
    ),
    (
        "creative_audit_logs",
        """CREATE TABLE creative_audit_logs (
            organization_id UUID NOT NULL,
            business_id UUID,
            actor_user_id UUID,
            action VARCHAR(100) NOT NULL,
            resource_type VARCHAR(64) NOT NULL,
            resource_id VARCHAR(100),
            details_json JSON NOT NULL DEFAULT '{}'::json,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            PRIMARY KEY (id),
            FOREIGN KEY (organization_id) REFERENCES organizations (id) ON DELETE CASCADE,
            FOREIGN KEY (business_id) REFERENCES businesses (id) ON DELETE SET NULL,
            FOREIGN KEY (actor_user_id) REFERENCES users (id) ON DELETE SET NULL
        )""",
        [
            "CREATE INDEX ix_creative_audit_logs_id ON creative_audit_logs (id)",
            "CREATE INDEX ix_creative_audit_logs_org ON creative_audit_logs (organization_id)",
            "CREATE INDEX ix_creative_audit_logs_biz ON creative_audit_logs (business_id)",
            "CREATE INDEX ix_creative_audit_logs_uid ON creative_audit_logs (actor_user_id)",
            "CREATE INDEX ix_creative_audit_logs_act ON creative_audit_logs (action)",
            "CREATE INDEX ix_caudit_org_created ON creative_audit_logs (organization_id, created_at DESC)",
        ],
    ),
]


def _apply_rls(table_name: str) -> None:
    op.execute(text(f"ALTER TABLE {table_name} ENABLE ROW LEVEL SECURITY"))
    op.execute(text(f"ALTER TABLE {table_name} FORCE ROW LEVEL SECURITY"))
    op.execute(text(f"DROP POLICY IF EXISTS tenant_isolation_policy ON {table_name}"))
    op.execute(
        text(
            f"CREATE POLICY tenant_isolation_policy ON {table_name} "
            f"FOR ALL USING (organization_id = current_setting('app.current_organization_id', true)::uuid)"
        )
    )


def _column_exists(inspector, table_name: str, column_name: str) -> bool:
    return any(c["name"] == column_name for c in inspector.get_columns(table_name))


def upgrade() -> None:
    bind = op.get_bind()
    existing_tables: set[str] = set()
    insp = None
    if not context.is_offline_mode():
        insp = inspect(bind)
        existing_tables = set(insp.get_table_names())

    for table_name, ddl, indexes in GLOBAL_TABLES:
        if table_name not in existing_tables:
            op.execute(text(ddl))
            for idx_sql in indexes:
                op.execute(text(idx_sql))

    for table_name, ddl, indexes in TENANT_TABLES:
        if table_name not in existing_tables:
            op.execute(text(ddl))
            for idx_sql in indexes:
                op.execute(text(idx_sql))
        _apply_rls(table_name)

    if insp is None or not _column_exists(insp, "campaign_asset_links", "creative_project_id"):
        op.execute(
            text(
                "ALTER TABLE campaign_asset_links "
                "ADD COLUMN IF NOT EXISTS creative_project_id UUID REFERENCES creative_projects(id) ON DELETE SET NULL"
            )
        )
        op.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_camp_asset_cproj ON campaign_asset_links (creative_project_id)"
            )
        )
    if insp is None or not _column_exists(insp, "campaign_asset_links", "creative_document_id"):
        op.execute(
            text(
                "ALTER TABLE campaign_asset_links "
                "ADD COLUMN IF NOT EXISTS creative_document_id UUID REFERENCES creative_documents(id) ON DELETE SET NULL"
            )
        )
        op.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_camp_asset_cdoc ON campaign_asset_links (creative_document_id)"
            )
        )
    if insp is None or not _column_exists(insp, "campaign_asset_links", "brand_asset_id"):
        op.execute(
            text(
                "ALTER TABLE campaign_asset_links "
                "ADD COLUMN IF NOT EXISTS brand_asset_id UUID REFERENCES creative_brand_assets(id) ON DELETE SET NULL"
            )
        )
        op.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_camp_asset_ba ON campaign_asset_links (brand_asset_id)"
            )
        )
    if insp is None or not _column_exists(insp, "content_schedules", "creative_document_id"):
        op.execute(
            text(
                "ALTER TABLE content_schedules "
                "ADD COLUMN IF NOT EXISTS creative_document_id UUID REFERENCES creative_documents(id) ON DELETE SET NULL"
            )
        )
        op.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_pub_sched_cdoc ON content_schedules (creative_document_id)"
            )
        )


def downgrade() -> None:
    op.execute(text("DROP INDEX IF EXISTS ix_pub_sched_cdoc"))
    op.execute(text("ALTER TABLE content_schedules DROP COLUMN IF EXISTS creative_document_id"))
    op.execute(text("DROP INDEX IF EXISTS ix_camp_asset_ba"))
    op.execute(text("DROP INDEX IF EXISTS ix_camp_asset_cdoc"))
    op.execute(text("DROP INDEX IF EXISTS ix_camp_asset_cproj"))
    op.execute(text("ALTER TABLE campaign_asset_links DROP COLUMN IF EXISTS brand_asset_id"))
    op.execute(text("ALTER TABLE campaign_asset_links DROP COLUMN IF EXISTS creative_document_id"))
    op.execute(text("ALTER TABLE campaign_asset_links DROP COLUMN IF EXISTS creative_project_id"))

    for table_name, _ddl, _indexes in reversed(TENANT_TABLES):
        op.execute(text(f"DROP POLICY IF EXISTS tenant_isolation_policy ON {table_name}"))
        op.execute(text(f"DROP TABLE IF EXISTS {table_name} CASCADE"))

    for table_name, _ddl, _indexes in reversed(GLOBAL_TABLES):
        op.execute(text(f"DROP TABLE IF EXISTS {table_name} CASCADE"))
