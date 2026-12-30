"""SocionAI Branding, Dynamic CMS, Pluggable Service Registry & Telephony Models.

Revision ID: 20261225_0041
Revises: 20261225_0040
"""

from sqlalchemy import text

from alembic import op

revision = "20261225_0041"
down_revision = "20261225_0040"
branch_labels = None
depends_on = None

_RLS_TABLES = [
    "tenant_brand_overrides",
    "telephony_call_logs",
    "agent_presence_states",
    "did_route_configs",
]


def upgrade() -> None:
    op.execute(
        text("""
        CREATE TABLE IF NOT EXISTS platform_brand_configs (
            id UUID NOT NULL PRIMARY KEY,
            version INTEGER NOT NULL DEFAULT 1,
            status VARCHAR(20) NOT NULL DEFAULT 'DRAFT',
            product_name VARCHAR(120) NOT NULL DEFAULT 'SocionAI',
            short_name VARCHAR(60) NOT NULL DEFAULT 'Socion',
            tagline VARCHAR(255) NOT NULL DEFAULT '',
            description TEXT NOT NULL DEFAULT '',
            logo_light_url VARCHAR(500),
            logo_dark_url VARCHAR(500),
            favicon_url VARCHAR(500),
            app_icon_url VARCHAR(500),
            login_banner_url VARCHAR(500),
            support_email VARCHAR(180) NOT NULL DEFAULT 'support@socionai.example.com',
            palette_tokens JSONB NOT NULL DEFAULT '{}'::jsonb,
            typography_tokens JSONB NOT NULL DEFAULT '{}'::jsonb,
            component_styles JSONB NOT NULL DEFAULT '{}'::jsonb,
            navigation_schema JSONB NOT NULL DEFAULT '{}'::jsonb,
            third_party_licenses JSONB NOT NULL DEFAULT '[]'::jsonb,
            custom_css TEXT,
            published_at TIMESTAMP WITH TIME ZONE,
            published_by UUID,
            change_summary VARCHAR(500),
            created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now(),
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now()
        );
    """)
    )
    op.execute(
        text("""
        CREATE TABLE IF NOT EXISTS tenant_brand_overrides (
            id UUID NOT NULL PRIMARY KEY,
            tenant_id UUID NOT NULL UNIQUE REFERENCES organizations(id) ON DELETE CASCADE,
            is_enabled BOOLEAN NOT NULL DEFAULT FALSE,
            custom_domain VARCHAR(255) UNIQUE,
            domain_verified BOOLEAN NOT NULL DEFAULT FALSE,
            product_name VARCHAR(120),
            short_name VARCHAR(60),
            tagline VARCHAR(255),
            logo_light_url VARCHAR(500),
            logo_dark_url VARCHAR(500),
            favicon_url VARCHAR(500),
            palette_tokens JSONB NOT NULL DEFAULT '{}'::jsonb,
            typography_tokens JSONB NOT NULL DEFAULT '{}'::jsonb,
            navigation_overrides JSONB NOT NULL DEFAULT '{}'::jsonb,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now(),
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now()
        );
    """)
    )
    op.execute(
        text("""
        CREATE TABLE IF NOT EXISTS pluggable_service_registry (
            id UUID NOT NULL PRIMARY KEY,
            service_key VARCHAR(80) NOT NULL UNIQUE,
            category VARCHAR(40) NOT NULL,
            display_name VARCHAR(120) NOT NULL,
            provider_code VARCHAR(60) NOT NULL,
            is_enabled BOOLEAN NOT NULL DEFAULT TRUE,
            is_default BOOLEAN NOT NULL DEFAULT FALSE,
            public_settings JSONB NOT NULL DEFAULT '{}'::jsonb,
            encrypted_secret_ref TEXT,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now(),
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now()
        );
    """)
    )
    op.execute(
        text("""
        CREATE TABLE IF NOT EXISTS cms_pages (
            id UUID NOT NULL PRIMARY KEY,
            slug VARCHAR(80) NOT NULL UNIQUE,
            title VARCHAR(200) NOT NULL,
            page_type VARCHAR(50) NOT NULL DEFAULT 'MARKETING',
            status VARCHAR(20) NOT NULL DEFAULT 'PUBLISHED',
            seo_title VARCHAR(200),
            seo_description VARCHAR(500),
            og_image_url VARCHAR(500),
            published_version INTEGER NOT NULL DEFAULT 1,
            published_at TIMESTAMP WITH TIME ZONE,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now(),
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now()
        );
    """)
    )
    op.execute(
        text("""
        CREATE TABLE IF NOT EXISTS cms_page_versions (
            id UUID NOT NULL PRIMARY KEY,
            page_id UUID NOT NULL REFERENCES cms_pages(id) ON DELETE CASCADE,
            version INTEGER NOT NULL DEFAULT 1,
            status VARCHAR(20) NOT NULL DEFAULT 'DRAFT',
            sections JSONB NOT NULL DEFAULT '[]'::jsonb,
            change_note TEXT,
            created_by UUID,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now(),
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now(),
            CONSTRAINT uq_cms_page_version UNIQUE (page_id, version)
        );
    """)
    )
    op.execute(
        text("""
        CREATE TABLE IF NOT EXISTS telephony_call_logs (
            id UUID NOT NULL PRIMARY KEY,
            tenant_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            agent_user_id UUID,
            provider_code VARCHAR(40) NOT NULL DEFAULT 'sandbox',
            direction VARCHAR(20) NOT NULL DEFAULT 'OUTBOUND',
            dial_mode VARCHAR(30) NOT NULL DEFAULT 'MANUAL',
            did_number VARCHAR(40),
            caller_number VARCHAR(40) NOT NULL,
            caller_name VARCHAR(150),
            status VARCHAR(30) NOT NULL DEFAULT 'COMPLETED',
            duration_sec INTEGER NOT NULL DEFAULT 0,
            talktime_sec INTEGER NOT NULL DEFAULT 0,
            disposition VARCHAR(80),
            sub_disposition VARCHAR(80),
            notes TEXT,
            recording_url VARCHAR(500),
            transcript_text TEXT,
            sentiment_label VARCHAR(30),
            sentiment_score INTEGER,
            lead_id UUID,
            follow_up_at TIMESTAMP WITH TIME ZONE,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now(),
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now()
        );
    """)
    )
    op.execute(
        text("""
        CREATE TABLE IF NOT EXISTS agent_presence_states (
            id UUID NOT NULL PRIMARY KEY,
            tenant_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            user_id UUID NOT NULL,
            status VARCHAR(30) NOT NULL DEFAULT 'ONLINE',
            reason VARCHAR(120),
            vpn_active BOOLEAN NOT NULL DEFAULT TRUE,
            auto_answer BOOLEAN NOT NULL DEFAULT FALSE,
            acw_active BOOLEAN NOT NULL DEFAULT FALSE,
            active_call_id UUID,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now(),
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now()
        );
    """)
    )
    op.execute(
        text("""
        CREATE TABLE IF NOT EXISTS did_route_configs (
            id UUID NOT NULL PRIMARY KEY,
            tenant_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            country_code VARCHAR(10) NOT NULL DEFAULT '+91',
            did_number VARCHAR(40) NOT NULL,
            route_type VARCHAR(30) NOT NULL DEFAULT 'USER_GROUP',
            target_ref VARCHAR(180),
            business_hours JSONB NOT NULL DEFAULT '{}'::jsonb,
            sticky_mode VARCHAR(30) NOT NULL DEFAULT 'LOOSELY_BIND',
            ring_strategy VARCHAR(30) NOT NULL DEFAULT 'ROUND_ROBIN',
            is_active BOOLEAN NOT NULL DEFAULT TRUE,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now(),
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now()
        );
    """)
    )

    for tbl in _RLS_TABLES:
        op.execute(text(f"ALTER TABLE {tbl} ENABLE ROW LEVEL SECURITY"))
        op.execute(text(f"ALTER TABLE {tbl} FORCE ROW LEVEL SECURITY"))
        op.execute(text(f"DROP POLICY IF EXISTS tenant_isolation_policy ON {tbl}"))
        op.execute(
            text(f"""
            CREATE POLICY tenant_isolation_policy ON {tbl}
                FOR ALL USING (tenant_id = current_setting('app.current_tenant_id', true)::uuid)
        """)
        )


def downgrade() -> None:
    for tbl in reversed(_RLS_TABLES):
        op.execute(text(f"DROP POLICY IF EXISTS tenant_isolation_policy ON {tbl};"))
        op.execute(text(f"DROP TABLE IF EXISTS {tbl} CASCADE;"))
    op.execute(text("DROP TABLE IF EXISTS cms_page_versions CASCADE;"))
    op.execute(text("DROP TABLE IF EXISTS cms_pages CASCADE;"))
    op.execute(text("DROP TABLE IF EXISTS pluggable_service_registry CASCADE;"))
    op.execute(text("DROP TABLE IF EXISTS platform_brand_configs CASCADE;"))
