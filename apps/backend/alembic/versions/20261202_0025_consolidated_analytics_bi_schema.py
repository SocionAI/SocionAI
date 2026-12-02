"""Consolidated Analytics, Business Intelligence & Enterprise Reporting Schema.

Revision ID: 20261202_0025
Revises: 20261201_0024
"""

from sqlalchemy import inspect, text

from alembic import context, op

revision = "20261202_0025"
down_revision = "20261201_0024"
branch_labels = None
depends_on = None

GLOBAL_TABLES = [
    (
        "analytics_metric_definitions",
        """CREATE TABLE analytics_metric_definitions (
            metric_key VARCHAR(96) NOT NULL,
            display_name VARCHAR(160) NOT NULL,
            category VARCHAR(48) NOT NULL,
            unit VARCHAR(32) NOT NULL DEFAULT 'count',
            aggregation_type VARCHAR(32) NOT NULL DEFAULT 'SUM',
            supported_providers_json JSON NOT NULL DEFAULT '[]'::json,
            is_financial BOOLEAN NOT NULL DEFAULT false,
            is_advertising BOOLEAN NOT NULL DEFAULT false,
            description TEXT,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            PRIMARY KEY (id),
            CONSTRAINT uq_analytics_metric_def_key UNIQUE (metric_key)
        )""",
        [
            "CREATE INDEX ix_analytics_metric_definitions_id ON analytics_metric_definitions (id)",
            "CREATE INDEX ix_analytics_metric_definitions_metric_key ON analytics_metric_definitions (metric_key)",
            "CREATE INDEX ix_analytics_metric_definitions_category ON analytics_metric_definitions (category)",
        ],
    ),
    (
        "bi_report_templates",
        """CREATE TABLE bi_report_templates (
            template_key VARCHAR(96) NOT NULL,
            name VARCHAR(160) NOT NULL,
            category VARCHAR(48) NOT NULL,
            description TEXT,
            default_config_json JSON NOT NULL DEFAULT '{}'::json,
            is_system BOOLEAN NOT NULL DEFAULT true,
            is_active BOOLEAN NOT NULL DEFAULT true,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            PRIMARY KEY (id),
            CONSTRAINT uq_bi_report_template_key UNIQUE (template_key)
        )""",
        [
            "CREATE INDEX ix_bi_report_templates_id ON bi_report_templates (id)",
            "CREATE INDEX ix_bi_report_templates_template_key ON bi_report_templates (template_key)",
            "CREATE INDEX ix_bi_report_templates_category ON bi_report_templates (category)",
        ],
    ),
]

TENANT_TABLES = [
    (
        "analytics_daily_rollups",
        """CREATE TABLE analytics_daily_rollups (
            organization_id UUID NOT NULL,
            business_id UUID,
            location_id UUID,
            provider_key VARCHAR(48) NOT NULL,
            external_account_id VARCHAR(160) NOT NULL DEFAULT 'org',
            scope_key VARCHAR(255) NOT NULL,
            metric_key VARCHAR(96) NOT NULL,
            rollup_date DATE NOT NULL,
            timezone_name VARCHAR(64) NOT NULL DEFAULT 'UTC',
            currency_code VARCHAR(16),
            metric_value NUMERIC(20, 6) NOT NULL DEFAULT 0,
            numerator_value NUMERIC(20, 6),
            denominator_value NUMERIC(20, 6),
            availability_status VARCHAR(40) NOT NULL DEFAULT 'AVAILABLE',
            freshness_status VARCHAR(32) NOT NULL DEFAULT 'FRESH',
            source_synced_at TIMESTAMP WITH TIME ZONE,
            dimensions_json JSON NOT NULL DEFAULT '{}'::json,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            PRIMARY KEY (id),
            CONSTRAINT uq_analytics_rollup_idempotent UNIQUE (
                organization_id, provider_key, scope_key, metric_key, rollup_date
            ),
            FOREIGN KEY (organization_id) REFERENCES organizations (id) ON DELETE CASCADE,
            FOREIGN KEY (business_id) REFERENCES businesses (id) ON DELETE SET NULL,
            FOREIGN KEY (location_id) REFERENCES business_locations (id) ON DELETE SET NULL
        )""",
        [
            "CREATE INDEX ix_analytics_daily_rollups_id ON analytics_daily_rollups (id)",
            "CREATE INDEX ix_analytics_daily_rollups_organization_id ON analytics_daily_rollups (organization_id)",
            "CREATE INDEX ix_analytics_daily_rollups_business_id ON analytics_daily_rollups (business_id)",
            "CREATE INDEX ix_analytics_daily_rollups_location_id ON analytics_daily_rollups (location_id)",
            "CREATE INDEX ix_analytics_daily_rollups_provider_key ON analytics_daily_rollups (provider_key)",
            "CREATE INDEX ix_analytics_daily_rollups_metric_key ON analytics_daily_rollups (metric_key)",
            "CREATE INDEX ix_analytics_daily_rollups_rollup_date ON analytics_daily_rollups (rollup_date)",
            "CREATE INDEX ix_analytics_rollups_org_created ON analytics_daily_rollups (organization_id, created_at DESC)",
            "CREATE INDEX ix_analytics_rollups_query ON analytics_daily_rollups (organization_id, provider_key, metric_key, rollup_date)",
        ],
    ),
    (
        "analytics_sync_runs",
        """CREATE TABLE analytics_sync_runs (
            organization_id UUID NOT NULL,
            provider_key VARCHAR(48) NOT NULL,
            connection_id UUID,
            external_account_id VARCHAR(160),
            status VARCHAR(32) NOT NULL DEFAULT 'SUCCEEDED',
            period_start DATE NOT NULL,
            period_end DATE NOT NULL,
            records_processed INTEGER NOT NULL DEFAULT 0,
            rate_limit_remaining INTEGER,
            freshness_lag_seconds INTEGER,
            sanitized_error TEXT,
            started_at TIMESTAMP WITH TIME ZONE NOT NULL,
            completed_at TIMESTAMP WITH TIME ZONE,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            PRIMARY KEY (id),
            FOREIGN KEY (organization_id) REFERENCES organizations (id) ON DELETE CASCADE,
            FOREIGN KEY (connection_id) REFERENCES integration_connections (id) ON DELETE SET NULL
        )""",
        [
            "CREATE INDEX ix_analytics_sync_runs_id ON analytics_sync_runs (id)",
            "CREATE INDEX ix_analytics_sync_runs_organization_id ON analytics_sync_runs (organization_id)",
            "CREATE INDEX ix_analytics_sync_runs_provider_key ON analytics_sync_runs (provider_key)",
            "CREATE INDEX ix_analytics_sync_runs_connection_id ON analytics_sync_runs (connection_id)",
            "CREATE INDEX ix_analytics_sync_runs_org_created ON analytics_sync_runs (organization_id, created_at DESC)",
            "CREATE INDEX ix_analytics_sync_runs_lookup ON analytics_sync_runs (organization_id, provider_key, status)",
        ],
    ),
    (
        "analytics_settings",
        """CREATE TABLE analytics_settings (
            organization_id UUID NOT NULL,
            ai_insights_enabled BOOLEAN NOT NULL DEFAULT true,
            default_timezone VARCHAR(64) NOT NULL DEFAULT 'UTC',
            default_currency VARCHAR(16) NOT NULL DEFAULT 'USD',
            updated_by_user_id UUID,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            PRIMARY KEY (id),
            CONSTRAINT uq_analytics_settings_org UNIQUE (organization_id),
            FOREIGN KEY (organization_id) REFERENCES organizations (id) ON DELETE CASCADE,
            FOREIGN KEY (updated_by_user_id) REFERENCES users (id) ON DELETE SET NULL
        )""",
        [
            "CREATE INDEX ix_analytics_settings_id ON analytics_settings (id)",
            "CREATE INDEX ix_analytics_settings_organization_id ON analytics_settings (organization_id)",
            "CREATE INDEX ix_analytics_settings_org_created ON analytics_settings (organization_id, created_at DESC)",
        ],
    ),
    (
        "bi_report_definitions",
        """CREATE TABLE bi_report_definitions (
            organization_id UUID NOT NULL,
            business_id UUID,
            template_key VARCHAR(96),
            name VARCHAR(160) NOT NULL,
            description TEXT,
            config_json JSON NOT NULL DEFAULT '{}'::json,
            created_by_user_id UUID,
            is_deleted BOOLEAN NOT NULL DEFAULT false,
            deleted_at TIMESTAMP WITH TIME ZONE,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            PRIMARY KEY (id),
            FOREIGN KEY (organization_id) REFERENCES organizations (id) ON DELETE CASCADE,
            FOREIGN KEY (business_id) REFERENCES businesses (id) ON DELETE SET NULL,
            FOREIGN KEY (created_by_user_id) REFERENCES users (id) ON DELETE SET NULL
        )""",
        [
            "CREATE INDEX ix_bi_report_definitions_id ON bi_report_definitions (id)",
            "CREATE INDEX ix_bi_report_definitions_organization_id ON bi_report_definitions (organization_id)",
            "CREATE INDEX ix_bi_report_definitions_business_id ON bi_report_definitions (business_id)",
            "CREATE INDEX ix_bi_report_definitions_template_key ON bi_report_definitions (template_key)",
            "CREATE INDEX ix_bi_report_defs_org_created ON bi_report_definitions (organization_id, created_at DESC)",
        ],
    ),
    (
        "bi_scheduled_reports",
        """CREATE TABLE bi_scheduled_reports (
            organization_id UUID NOT NULL,
            report_definition_id UUID NOT NULL,
            name VARCHAR(160) NOT NULL,
            frequency VARCHAR(32) NOT NULL DEFAULT 'WEEKLY',
            cron_expression VARCHAR(64),
            timezone_name VARCHAR(64) NOT NULL DEFAULT 'UTC',
            export_format VARCHAR(16) NOT NULL DEFAULT 'PDF',
            is_active BOOLEAN NOT NULL DEFAULT true,
            next_run_at TIMESTAMP WITH TIME ZONE,
            last_run_at TIMESTAMP WITH TIME ZONE,
            last_status VARCHAR(32),
            idempotency_token VARCHAR(128),
            created_by_user_id UUID,
            is_deleted BOOLEAN NOT NULL DEFAULT false,
            deleted_at TIMESTAMP WITH TIME ZONE,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            PRIMARY KEY (id),
            FOREIGN KEY (organization_id) REFERENCES organizations (id) ON DELETE CASCADE,
            FOREIGN KEY (report_definition_id) REFERENCES bi_report_definitions (id) ON DELETE CASCADE,
            FOREIGN KEY (created_by_user_id) REFERENCES users (id) ON DELETE SET NULL
        )""",
        [
            "CREATE INDEX ix_bi_scheduled_reports_id ON bi_scheduled_reports (id)",
            "CREATE INDEX ix_bi_scheduled_reports_organization_id ON bi_scheduled_reports (organization_id)",
            "CREATE INDEX ix_bi_scheduled_reports_report_definition_id ON bi_scheduled_reports (report_definition_id)",
            "CREATE INDEX ix_bi_sched_reports_org_created ON bi_scheduled_reports (organization_id, created_at DESC)",
            "CREATE INDEX ix_bi_sched_reports_due ON bi_scheduled_reports (is_active, next_run_at)",
        ],
    ),
    (
        "bi_report_recipients",
        """CREATE TABLE bi_report_recipients (
            organization_id UUID NOT NULL,
            scheduled_report_id UUID NOT NULL,
            recipient_type VARCHAR(32) NOT NULL DEFAULT 'USER',
            user_id UUID,
            email VARCHAR(255) NOT NULL,
            is_verified BOOLEAN NOT NULL DEFAULT true,
            is_active BOOLEAN NOT NULL DEFAULT true,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            PRIMARY KEY (id),
            CONSTRAINT uq_bi_report_recipient_email UNIQUE (scheduled_report_id, email),
            FOREIGN KEY (organization_id) REFERENCES organizations (id) ON DELETE CASCADE,
            FOREIGN KEY (scheduled_report_id) REFERENCES bi_scheduled_reports (id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE SET NULL
        )""",
        [
            "CREATE INDEX ix_bi_report_recipients_id ON bi_report_recipients (id)",
            "CREATE INDEX ix_bi_report_recipients_organization_id ON bi_report_recipients (organization_id)",
            "CREATE INDEX ix_bi_report_recipients_scheduled_report_id ON bi_report_recipients (scheduled_report_id)",
            "CREATE INDEX ix_bi_report_recips_org_created ON bi_report_recipients (organization_id, created_at DESC)",
        ],
    ),
    (
        "bi_report_executions",
        """CREATE TABLE bi_report_executions (
            organization_id UUID NOT NULL,
            report_definition_id UUID NOT NULL,
            scheduled_report_id UUID,
            export_format VARCHAR(16) NOT NULL,
            status VARCHAR(32) NOT NULL DEFAULT 'COMPLETED',
            s3_key VARCHAR(512),
            filename VARCHAR(255) NOT NULL,
            file_size_bytes BIGINT NOT NULL DEFAULT 0,
            row_count INTEGER NOT NULL DEFAULT 0,
            checksum_sha256 VARCHAR(64),
            error_message TEXT,
            executed_by_user_id UUID,
            started_at TIMESTAMP WITH TIME ZONE NOT NULL,
            completed_at TIMESTAMP WITH TIME ZONE,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            PRIMARY KEY (id),
            FOREIGN KEY (organization_id) REFERENCES organizations (id) ON DELETE CASCADE,
            FOREIGN KEY (report_definition_id) REFERENCES bi_report_definitions (id) ON DELETE CASCADE,
            FOREIGN KEY (scheduled_report_id) REFERENCES bi_scheduled_reports (id) ON DELETE SET NULL,
            FOREIGN KEY (executed_by_user_id) REFERENCES users (id) ON DELETE SET NULL
        )""",
        [
            "CREATE INDEX ix_bi_report_executions_id ON bi_report_executions (id)",
            "CREATE INDEX ix_bi_report_executions_organization_id ON bi_report_executions (organization_id)",
            "CREATE INDEX ix_bi_report_executions_report_definition_id ON bi_report_executions (report_definition_id)",
            "CREATE INDEX ix_bi_report_executions_scheduled_report_id ON bi_report_executions (scheduled_report_id)",
            "CREATE INDEX ix_bi_report_execs_org_created ON bi_report_executions (organization_id, created_at DESC)",
        ],
    ),
    (
        "analytics_ai_insights",
        """CREATE TABLE analytics_ai_insights (
            organization_id UUID NOT NULL,
            business_id UUID,
            provider_key VARCHAR(48),
            period_start DATE NOT NULL,
            period_end DATE NOT NULL,
            summary_text TEXT NOT NULL,
            observations_json JSON NOT NULL DEFAULT '[]'::json,
            recommendations_json JSON NOT NULL DEFAULT '[]'::json,
            supporting_metrics_json JSON NOT NULL DEFAULT '{}'::json,
            ai_provider_key VARCHAR(48) NOT NULL DEFAULT 'sandbox',
            model_key VARCHAR(96) NOT NULL DEFAULT 'sandbox-bi-v1',
            prompt_tokens INTEGER NOT NULL DEFAULT 0,
            completion_tokens INTEGER NOT NULL DEFAULT 0,
            is_sandbox BOOLEAN NOT NULL DEFAULT true,
            created_by_user_id UUID,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            PRIMARY KEY (id),
            FOREIGN KEY (organization_id) REFERENCES organizations (id) ON DELETE CASCADE,
            FOREIGN KEY (business_id) REFERENCES businesses (id) ON DELETE SET NULL,
            FOREIGN KEY (created_by_user_id) REFERENCES users (id) ON DELETE SET NULL
        )""",
        [
            "CREATE INDEX ix_analytics_ai_insights_id ON analytics_ai_insights (id)",
            "CREATE INDEX ix_analytics_ai_insights_organization_id ON analytics_ai_insights (organization_id)",
            "CREATE INDEX ix_analytics_ai_insights_business_id ON analytics_ai_insights (business_id)",
            "CREATE INDEX ix_analytics_ai_insights_org_created ON analytics_ai_insights (organization_id, created_at DESC)",
        ],
    ),
    (
        "analytics_audit_logs",
        """CREATE TABLE analytics_audit_logs (
            organization_id UUID NOT NULL,
            actor_user_id UUID,
            action VARCHAR(80) NOT NULL,
            resource_type VARCHAR(64) NOT NULL,
            resource_id VARCHAR(96),
            details_json JSON NOT NULL DEFAULT '{}'::json,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            PRIMARY KEY (id),
            FOREIGN KEY (organization_id) REFERENCES organizations (id) ON DELETE CASCADE,
            FOREIGN KEY (actor_user_id) REFERENCES users (id) ON DELETE SET NULL
        )""",
        [
            "CREATE INDEX ix_analytics_audit_logs_id ON analytics_audit_logs (id)",
            "CREATE INDEX ix_analytics_audit_logs_organization_id ON analytics_audit_logs (organization_id)",
            "CREATE INDEX ix_analytics_audit_logs_action ON analytics_audit_logs (action)",
            "CREATE INDEX ix_analytics_audit_org_created ON analytics_audit_logs (organization_id, created_at DESC)",
        ],
    ),
]


def upgrade() -> None:
    offline = context.is_offline_mode()
    inspector = None if offline else inspect(op.get_bind())

    for name, create_sql, indexes in GLOBAL_TABLES:
        if inspector is None or not inspector.has_table(name):
            op.execute(create_sql)
            for idx_sql in indexes:
                op.execute(idx_sql)

    for name, create_sql, indexes in TENANT_TABLES:
        exists = inspector is not None and inspector.has_table(name)
        if not exists:
            op.execute(create_sql)
            for idx_sql in indexes:
                op.execute(idx_sql)
        op.execute(f'ALTER TABLE "{name}" ENABLE ROW LEVEL SECURITY')
        op.execute(f'ALTER TABLE "{name}" FORCE ROW LEVEL SECURITY')
        op.execute(f'DROP POLICY IF EXISTS tenant_isolation_policy ON "{name}"')
        op.execute(
            text(
                f"""CREATE POLICY tenant_isolation_policy ON "{name}"
                FOR ALL
                USING (organization_id = NULLIF(current_setting('app.current_organization_id', true), '')::uuid)
                WITH CHECK (organization_id = NULLIF(current_setting('app.current_organization_id', true), '')::uuid)"""
            )
        )


def downgrade() -> None:
    for name, _, _ in reversed(TENANT_TABLES):
        op.execute(f'DROP POLICY IF EXISTS tenant_isolation_policy ON "{name}"')
        op.execute(f'DROP TABLE IF EXISTS "{name}" CASCADE')
    for name, _, _ in reversed(GLOBAL_TABLES):
        op.execute(f'DROP TABLE IF EXISTS "{name}" CASCADE')
