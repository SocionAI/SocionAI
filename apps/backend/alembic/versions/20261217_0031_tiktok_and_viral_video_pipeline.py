"""TikTok Integration & AI Viral Video Pipeline Tables with PostgreSQL RLS.

Revision ID: 20261217_0031
Revises: 20261215_0030
"""

from alembic import op

revision = "20261217_0031"
down_revision = "20261215_0030"
branch_labels = None
depends_on = None


def _enable_org_rls(table: str) -> None:
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
    op.execute(
        f"""
        CREATE POLICY tenant_isolation_policy ON {table}
        FOR ALL
        USING (organization_id = current_setting('app.current_tenant_id', true)::uuid)
        """
    )


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE tiktok_accounts (
            id UUID PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            connection_id UUID NOT NULL REFERENCES integration_connections(id) ON DELETE CASCADE,
            open_id VARCHAR(128) NOT NULL,
            union_id VARCHAR(128),
            username VARCHAR(128),
            display_name VARCHAR(200) NOT NULL,
            avatar_url TEXT,
            profile_deep_link TEXT,
            follower_count INTEGER NOT NULL DEFAULT 0,
            following_count INTEGER NOT NULL DEFAULT 0,
            likes_count INTEGER NOT NULL DEFAULT 0,
            video_count INTEGER NOT NULL DEFAULT 0,
            is_verified BOOLEAN NOT NULL DEFAULT false,
            granted_scopes_json JSON NOT NULL DEFAULT '[]'::json,
            metadata_json JSON NOT NULL DEFAULT '{}'::json,
            last_synced_at TIMESTAMPTZ,
            created_at TIMESTAMPTZ NOT NULL,
            updated_at TIMESTAMPTZ NOT NULL,
            is_deleted BOOLEAN NOT NULL DEFAULT false,
            deleted_at TIMESTAMPTZ,
            CONSTRAINT uq_tiktok_accounts_org_open_id UNIQUE (organization_id, open_id)
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_tiktok_accounts_org_created ON tiktok_accounts (organization_id, created_at DESC)"
    )
    op.execute("CREATE INDEX ix_tiktok_accounts_conn ON tiktok_accounts (connection_id)")
    _enable_org_rls("tiktok_accounts")

    op.execute(
        """
        CREATE TABLE tiktok_business_mappings (
            id UUID PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tiktok_account_db_id UUID NOT NULL REFERENCES tiktok_accounts(id) ON DELETE CASCADE,
            business_id UUID NOT NULL REFERENCES businesses(id) ON DELETE CASCADE,
            location_id UUID REFERENCES business_locations(id) ON DELETE SET NULL,
            is_default BOOLEAN NOT NULL DEFAULT true,
            created_at TIMESTAMPTZ NOT NULL,
            updated_at TIMESTAMPTZ NOT NULL,
            is_deleted BOOLEAN NOT NULL DEFAULT false,
            deleted_at TIMESTAMPTZ,
            CONSTRAINT uq_tiktok_mapping_org_acct_biz UNIQUE (organization_id, tiktok_account_db_id, business_id)
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_tiktok_mappings_org_created ON tiktok_business_mappings (organization_id, created_at DESC)"
    )
    op.execute("CREATE INDEX ix_tiktok_mappings_biz ON tiktok_business_mappings (business_id)")
    _enable_org_rls("tiktok_business_mappings")

    op.execute(
        """
        CREATE TABLE tiktok_videos (
            id UUID PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tiktok_account_db_id UUID NOT NULL REFERENCES tiktok_accounts(id) ON DELETE CASCADE,
            business_id UUID REFERENCES businesses(id) ON DELETE SET NULL,
            location_id UUID REFERENCES business_locations(id) ON DELETE SET NULL,
            publish_id VARCHAR(160),
            tiktok_video_id VARCHAR(160),
            share_url TEXT,
            title VARCHAR(300) NOT NULL,
            caption TEXT NOT NULL DEFAULT '',
            privacy_level VARCHAR(48) NOT NULL DEFAULT 'PUBLIC_TO_EVERYONE',
            disable_duet BOOLEAN NOT NULL DEFAULT false,
            disable_comment BOOLEAN NOT NULL DEFAULT false,
            disable_stitch BOOLEAN NOT NULL DEFAULT false,
            source_s3_key TEXT,
            source_video_url TEXT,
            duration_seconds INTEGER,
            lifecycle_status VARCHAR(32) NOT NULL DEFAULT 'DRAFT',
            idempotency_key VARCHAR(128),
            last_error TEXT,
            published_at TIMESTAMPTZ,
            metadata_json JSON NOT NULL DEFAULT '{}'::json,
            created_at TIMESTAMPTZ NOT NULL,
            updated_at TIMESTAMPTZ NOT NULL,
            is_deleted BOOLEAN NOT NULL DEFAULT false,
            deleted_at TIMESTAMPTZ
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_tiktok_videos_org_created ON tiktok_videos (organization_id, created_at DESC)"
    )
    op.execute("CREATE INDEX ix_tiktok_videos_acct ON tiktok_videos (tiktok_account_db_id)")
    op.execute("CREATE INDEX ix_tiktok_videos_biz ON tiktok_videos (business_id)")
    _enable_org_rls("tiktok_videos")

    op.execute(
        """
        CREATE TABLE viral_video_runs (
            id UUID PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            business_id UUID REFERENCES businesses(id) ON DELETE SET NULL,
            created_by_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
            topic VARCHAR(300) NOT NULL,
            niche VARCHAR(120) NOT NULL DEFAULT 'general',
            aspect_ratio VARCHAR(16) NOT NULL DEFAULT '9:16',
            scene_count INTEGER NOT NULL DEFAULT 3,
            status VARCHAR(32) NOT NULL DEFAULT 'QUEUED',
            concept_title VARCHAR(300),
            caption TEXT,
            hashtags_json JSON NOT NULL DEFAULT '[]'::json,
            scene_prompts_json JSON NOT NULL DEFAULT '[]'::json,
            scene_video_urls_json JSON NOT NULL DEFAULT '[]'::json,
            audio_prompt TEXT,
            audio_url TEXT,
            final_video_url TEXT,
            target_platforms_json JSON NOT NULL DEFAULT '[]'::json,
            publish_results_json JSON NOT NULL DEFAULT '{}'::json,
            auto_publish BOOLEAN NOT NULL DEFAULT true,
            is_sandbox BOOLEAN NOT NULL DEFAULT false,
            idempotency_key VARCHAR(128),
            error_message TEXT,
            completed_at TIMESTAMPTZ,
            created_at TIMESTAMPTZ NOT NULL,
            updated_at TIMESTAMPTZ NOT NULL,
            is_deleted BOOLEAN NOT NULL DEFAULT false,
            deleted_at TIMESTAMPTZ
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_viral_video_runs_org_created ON viral_video_runs (organization_id, created_at DESC)"
    )
    op.execute("CREATE INDEX ix_viral_video_runs_biz ON viral_video_runs (business_id)")
    _enable_org_rls("viral_video_runs")


def downgrade() -> None:
    for table in (
        "viral_video_runs",
        "tiktok_videos",
        "tiktok_business_mappings",
        "tiktok_accounts",
    ):
        op.execute(f"DROP POLICY IF EXISTS tenant_isolation_policy ON {table}")
        op.execute(f"DROP TABLE IF EXISTS {table}")
