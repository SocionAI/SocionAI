"""Enterprise White-Label, Developer Ecosystem & Compliance Retention Schema (Phase 4).

Revision ID: 20261217_0036
Revises: 20261217_0035
"""

from sqlalchemy import inspect, text

from alembic import context, op

revision = "20261217_0036"
down_revision = "20261217_0035"
branch_labels = None
depends_on = None

_TABLES = [
    (
        "white_label_configs",
        """CREATE TABLE white_label_configs (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            brand_name VARCHAR(160) NOT NULL,
            custom_domain VARCHAR(255),
            logo_url VARCHAR(500),
            primary_color VARCHAR(32) NOT NULL DEFAULT '#E32200',
            accent_color VARCHAR(32) NOT NULL DEFAULT '#100D08',
            support_email VARCHAR(255),
            is_active BOOLEAN NOT NULL DEFAULT true,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT uq_whitelabel_org UNIQUE (organization_id),
            CONSTRAINT ck_whitelabel_tenant CHECK (tenant_id = organization_id)
        )""",
        ["CREATE INDEX ix_whitelabel_org ON white_label_configs (organization_id)"],
    ),
    (
        "tenant_api_keys",
        """CREATE TABLE tenant_api_keys (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            name VARCHAR(160) NOT NULL,
            key_prefix VARCHAR(24) NOT NULL,
            key_hash VARCHAR(128) NOT NULL,
            scopes_json JSONB NOT NULL DEFAULT '[]'::jsonb,
            status VARCHAR(32) NOT NULL DEFAULT 'ACTIVE',
            last_used_at TIMESTAMP WITH TIME ZONE,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_api_keys_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_api_keys_org ON tenant_api_keys (organization_id)",
            "CREATE INDEX ix_api_keys_hash ON tenant_api_keys (key_hash)",
        ],
    ),
    (
        "tenant_webhook_subscriptions",
        """CREATE TABLE tenant_webhook_subscriptions (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            name VARCHAR(160) NOT NULL,
            target_url VARCHAR(500) NOT NULL,
            events_json JSONB NOT NULL DEFAULT '[]'::jsonb,
            signing_secret_hash VARCHAR(128) NOT NULL,
            is_active BOOLEAN NOT NULL DEFAULT true,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_webhooks_tenant CHECK (tenant_id = organization_id)
        )""",
        ["CREATE INDEX ix_webhooks_org ON tenant_webhook_subscriptions (organization_id)"],
    ),
    (
        "data_retention_policies",
        """CREATE TABLE data_retention_policies (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            resource_type VARCHAR(80) NOT NULL,
            retention_days INTEGER NOT NULL DEFAULT 365,
            archive_enabled BOOLEAN NOT NULL DEFAULT true,
            status VARCHAR(32) NOT NULL DEFAULT 'ACTIVE',
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_retention_tenant CHECK (tenant_id = organization_id)
        )""",
        ["CREATE INDEX ix_retention_org ON data_retention_policies (organization_id)"],
    ),
    (
        "compliance_export_jobs",
        """CREATE TABLE compliance_export_jobs (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            export_type VARCHAR(64) NOT NULL DEFAULT 'GDPR_FULL',
            status VARCHAR(32) NOT NULL DEFAULT 'COMPLETED',
            requested_by_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
            record_count INTEGER NOT NULL DEFAULT 0,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_comp_export_tenant CHECK (tenant_id = organization_id)
        )""",
        ["CREATE INDEX ix_comp_export_org ON compliance_export_jobs (organization_id)"],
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


def upgrade() -> None:
    if context.is_offline_mode():
        for name, ddl, indexes in _TABLES:
            op.execute(text(ddl))
            for idx in indexes:
                op.execute(text(idx))
            _apply_rls(name)
        return

    bind = op.get_bind()
    inspector = inspect(bind)
    for name, ddl, indexes in _TABLES:
        if not inspector.has_table(name):
            op.execute(text(ddl))
            for idx in indexes:
                op.execute(text(idx))
        _apply_rls(name)


def downgrade() -> None:
    for name, _, _ in reversed(_TABLES):
        op.execute(text(f"DROP TABLE IF EXISTS {name} CASCADE"))
