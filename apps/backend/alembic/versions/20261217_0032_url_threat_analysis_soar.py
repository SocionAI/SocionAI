"""Automated URL Phishing & Threat Analysis SOAR Table with PostgreSQL RLS.

Revision ID: 20261217_0032
Revises: 20261217_0031
"""

from alembic import op

revision = "20261217_0032"
down_revision = "20261217_0031"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE url_threat_analyses (
            id UUID PRIMARY KEY,
            environment_key VARCHAR(16) NOT NULL,
            organization_id UUID REFERENCES organizations(id) ON DELETE CASCADE,
            submitted_url TEXT NOT NULL,
            normalized_url TEXT NOT NULL,
            final_url TEXT,
            source_channel VARCHAR(32) NOT NULL DEFAULT 'manual',
            engine_mode VARCHAR(32) NOT NULL DEFAULT 'hybrid',
            engine_used VARCHAR(32) NOT NULL DEFAULT 'socionai_native',
            verdict VARCHAR(24) NOT NULL DEFAULT 'SAFE',
            severity VARCHAR(24) NOT NULL DEFAULT 'LOW',
            risk_score INTEGER NOT NULL DEFAULT 0,
            ai_summary TEXT NOT NULL DEFAULT '',
            redirect_chain_json JSONB NOT NULL DEFAULT '[]'::jsonb,
            iocs_json JSONB NOT NULL DEFAULT '{}'::jsonb,
            notified_channels_json JSONB NOT NULL DEFAULT '[]'::jsonb,
            status VARCHAR(24) NOT NULL DEFAULT 'COMPLETED',
            security_event_id UUID REFERENCES platform_security_events(id) ON DELETE SET NULL,
            related_incident_id UUID REFERENCES platform_incidents(id) ON DELETE SET NULL,
            created_by_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
        """
    )
    op.execute("CREATE INDEX ix_url_threat_env ON url_threat_analyses (environment_key)")
    op.execute("CREATE INDEX ix_url_threat_org ON url_threat_analyses (organization_id)")
    op.execute("CREATE INDEX ix_url_threat_source ON url_threat_analyses (source_channel)")
    op.execute("CREATE INDEX ix_url_threat_verdict ON url_threat_analyses (verdict)")
    op.execute("CREATE INDEX ix_url_threat_severity ON url_threat_analyses (severity)")
    op.execute("CREATE INDEX ix_url_threat_status ON url_threat_analyses (status)")
    op.execute("CREATE INDEX ix_url_threat_sec_evt ON url_threat_analyses (security_event_id)")
    op.execute("CREATE INDEX ix_url_threat_inc ON url_threat_analyses (related_incident_id)")
    op.execute("CREATE INDEX ix_url_threat_actor ON url_threat_analyses (created_by_user_id)")
    op.execute(
        "CREATE INDEX ix_url_threat_org_created ON url_threat_analyses (organization_id, created_at DESC)"
    )
    op.execute(
        "CREATE INDEX ix_url_threat_env_sev ON url_threat_analyses (environment_key, severity, created_at DESC)"
    )

    op.execute("ALTER TABLE url_threat_analyses ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE url_threat_analyses FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY tenant_isolation_policy ON url_threat_analyses
        FOR ALL
        USING (
            organization_id = current_setting('app.current_tenant_id', true)::uuid
            OR NULLIF(current_setting('app.current_tenant_id', true), '') IS NULL
        )
        """
    )


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS tenant_isolation_policy ON url_threat_analyses")
    op.execute("DROP TABLE IF EXISTS url_threat_analyses")
