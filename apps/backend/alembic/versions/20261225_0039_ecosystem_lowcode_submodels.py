"""Ecosystem, Low-Code, Voice AI, Search & Deeper Sub-Models (Phase 8A).

Revision ID: 20261225_0039
Revises: 20261217_0038
"""

from sqlalchemy import inspect, text

from alembic import context, op

revision = "20261225_0039"
down_revision = "20261217_0038"
branch_labels = None
depends_on = None

_GLOBAL_TABLES = [
    (
        "plugin_marketplace_items",
        """CREATE TABLE plugin_marketplace_items (
            id UUID NOT NULL PRIMARY KEY,
            slug VARCHAR(120) NOT NULL UNIQUE,
            name VARCHAR(160) NOT NULL,
            category VARCHAR(64) NOT NULL DEFAULT 'INTEGRATION',
            version VARCHAR(32) NOT NULL DEFAULT '1.0.0',
            summary VARCHAR(400) NOT NULL,
            manifest_json JSONB NOT NULL DEFAULT '{}'::jsonb,
            is_verified BOOLEAN NOT NULL DEFAULT true,
            is_published BOOLEAN NOT NULL DEFAULT true,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL
        )""",
        ["CREATE INDEX ix_plugin_marketplace_cat ON plugin_marketplace_items (category)"],
    ),
    (
        "sdk_distribution_specs",
        """CREATE TABLE sdk_distribution_specs (
            id UUID NOT NULL PRIMARY KEY,
            sdk_key VARCHAR(80) NOT NULL UNIQUE,
            language VARCHAR(48) NOT NULL,
            package_name VARCHAR(160) NOT NULL,
            latest_version VARCHAR(32) NOT NULL DEFAULT '1.0.0',
            docs_url VARCHAR(300) NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL
        )""",
        [],
    ),
    (
        "reference_countries",
        """CREATE TABLE reference_countries (
            id UUID NOT NULL PRIMARY KEY,
            code VARCHAR(8) NOT NULL UNIQUE,
            name VARCHAR(120) NOT NULL,
            is_active BOOLEAN NOT NULL DEFAULT true,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL
        )""",
        [],
    ),
    (
        "reference_currencies",
        """CREATE TABLE reference_currencies (
            id UUID NOT NULL PRIMARY KEY,
            code VARCHAR(8) NOT NULL UNIQUE,
            name VARCHAR(80) NOT NULL,
            symbol VARCHAR(12) NOT NULL DEFAULT '$',
            is_active BOOLEAN NOT NULL DEFAULT true,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL
        )""",
        [],
    ),
    (
        "reference_languages",
        """CREATE TABLE reference_languages (
            id UUID NOT NULL PRIMARY KEY,
            code VARCHAR(16) NOT NULL UNIQUE,
            name VARCHAR(80) NOT NULL,
            is_active BOOLEAN NOT NULL DEFAULT true,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL
        )""",
        [],
    ),
]

_TENANT_TABLES = [
    (
        "tenant_plugin_installations",
        """CREATE TABLE tenant_plugin_installations (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            plugin_id UUID NOT NULL REFERENCES plugin_marketplace_items(id) ON DELETE CASCADE,
            status VARCHAR(32) NOT NULL DEFAULT 'INSTALLED',
            config_json JSONB NOT NULL DEFAULT '{}'::jsonb,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_tenant_plugin_install_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_tenant_plugin_install_org ON tenant_plugin_installations (organization_id)",
            "CREATE INDEX ix_tenant_plugin_install_tenant_created ON tenant_plugin_installations (tenant_id, created_at DESC)",
        ],
    ),
    (
        "plugin_reviews",
        """CREATE TABLE plugin_reviews (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            plugin_id UUID NOT NULL REFERENCES plugin_marketplace_items(id) ON DELETE CASCADE,
            rating INTEGER NOT NULL DEFAULT 5,
            comment TEXT NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_plugin_reviews_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_plugin_reviews_org ON plugin_reviews (organization_id)",
            "CREATE INDEX ix_plugin_reviews_tenant_created ON plugin_reviews (tenant_id, created_at DESC)",
        ],
    ),
    (
        "developer_apps",
        """CREATE TABLE developer_apps (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            name VARCHAR(120) NOT NULL,
            client_id VARCHAR(80) NOT NULL UNIQUE,
            client_secret_hash VARCHAR(128) NOT NULL,
            redirect_uris JSONB NOT NULL DEFAULT '[]'::jsonb,
            scopes JSONB NOT NULL DEFAULT '[]'::jsonb,
            status VARCHAR(32) NOT NULL DEFAULT 'ACTIVE',
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_developer_apps_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_developer_apps_org ON developer_apps (organization_id)",
            "CREATE INDEX ix_developer_apps_tenant_created ON developer_apps (tenant_id, created_at DESC)",
        ],
    ),
    (
        "low_code_components",
        """CREATE TABLE low_code_components (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            name VARCHAR(120) NOT NULL,
            component_type VARCHAR(48) NOT NULL DEFAULT 'FORM',
            schema_json JSONB NOT NULL DEFAULT '{}'::jsonb,
            is_published BOOLEAN NOT NULL DEFAULT false,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_low_code_comp_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_low_code_comp_org ON low_code_components (organization_id)",
            "CREATE INDEX ix_low_code_comp_tenant_created ON low_code_components (tenant_id, created_at DESC)",
        ],
    ),
    (
        "visual_workflow_definitions",
        """CREATE TABLE visual_workflow_definitions (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            name VARCHAR(140) NOT NULL,
            trigger_type VARCHAR(64) NOT NULL DEFAULT 'WEBHOOK',
            nodes_json JSONB NOT NULL DEFAULT '[]'::jsonb,
            edges_json JSONB NOT NULL DEFAULT '[]'::jsonb,
            is_active BOOLEAN NOT NULL DEFAULT true,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_visual_wf_def_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_visual_wf_def_org ON visual_workflow_definitions (organization_id)",
            "CREATE INDEX ix_visual_wf_def_tenant_created ON visual_workflow_definitions (tenant_id, created_at DESC)",
        ],
    ),
    (
        "visual_workflow_executions",
        """CREATE TABLE visual_workflow_executions (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            workflow_id UUID NOT NULL REFERENCES visual_workflow_definitions(id) ON DELETE CASCADE,
            status VARCHAR(32) NOT NULL DEFAULT 'COMPLETED',
            input_json JSONB NOT NULL DEFAULT '{}'::jsonb,
            output_json JSONB NOT NULL DEFAULT '{}'::jsonb,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_visual_wf_exec_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_visual_wf_exec_org ON visual_workflow_executions (organization_id)",
            "CREATE INDEX ix_visual_wf_exec_wf ON visual_workflow_executions (workflow_id)",
            "CREATE INDEX ix_visual_wf_exec_tenant_created ON visual_workflow_executions (tenant_id, created_at DESC)",
        ],
    ),
    (
        "voice_ai_interactions",
        """CREATE TABLE voice_ai_interactions (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            ivr_queue_id UUID REFERENCES ivr_queue_configs(id) ON DELETE SET NULL,
            caller_number_masked VARCHAR(32) NOT NULL,
            recording_consent_granted BOOLEAN NOT NULL DEFAULT true,
            transcript TEXT NOT NULL DEFAULT '',
            sentiment VARCHAR(32) NOT NULL DEFAULT 'NEUTRAL',
            status VARCHAR(32) NOT NULL DEFAULT 'COMPLETED',
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_voice_ai_inter_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_voice_ai_inter_org ON voice_ai_interactions (organization_id)",
            "CREATE INDEX ix_voice_ai_inter_tenant_created ON voice_ai_interactions (tenant_id, created_at DESC)",
        ],
    ),
    (
        "enterprise_search_documents",
        """CREATE TABLE enterprise_search_documents (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            entity_type VARCHAR(64) NOT NULL,
            entity_id VARCHAR(80) NOT NULL,
            title VARCHAR(200) NOT NULL,
            snippet TEXT NOT NULL DEFAULT '',
            tags_json JSONB NOT NULL DEFAULT '[]'::jsonb,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_ent_search_docs_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_ent_search_docs_org ON enterprise_search_documents (organization_id)",
            "CREATE INDEX ix_ent_search_docs_tenant_created ON enterprise_search_documents (tenant_id, created_at DESC)",
        ],
    ),
    (
        "saved_searches",
        """CREATE TABLE saved_searches (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            name VARCHAR(120) NOT NULL,
            query_text VARCHAR(240) NOT NULL,
            filters_json JSONB NOT NULL DEFAULT '{}'::jsonb,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_saved_searches_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_saved_searches_org ON saved_searches (organization_id)",
            "CREATE INDEX ix_saved_searches_tenant_created ON saved_searches (tenant_id, created_at DESC)",
        ],
    ),
    (
        "enterprise_collaboration_teams",
        """CREATE TABLE enterprise_collaboration_teams (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            name VARCHAR(120) NOT NULL,
            description VARCHAR(300) NOT NULL DEFAULT '',
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_ent_collab_teams_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_ent_collab_teams_org ON enterprise_collaboration_teams (organization_id)",
            "CREATE INDEX ix_ent_collab_teams_tenant_created ON enterprise_collaboration_teams (tenant_id, created_at DESC)",
        ],
    ),
    (
        "enterprise_collaboration_messages",
        """CREATE TABLE enterprise_collaboration_messages (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            team_id UUID NOT NULL REFERENCES enterprise_collaboration_teams(id) ON DELETE CASCADE,
            sender_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
            body TEXT NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_ent_collab_msgs_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_ent_collab_msgs_org ON enterprise_collaboration_messages (organization_id)",
            "CREATE INDEX ix_ent_collab_msgs_team ON enterprise_collaboration_messages (team_id)",
            "CREATE INDEX ix_ent_collab_msgs_tenant_created ON enterprise_collaboration_messages (tenant_id, created_at DESC)",
        ],
    ),
    (
        "crm_lead_routing_rules",
        """CREATE TABLE crm_lead_routing_rules (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            name VARCHAR(120) NOT NULL,
            criteria_json JSONB NOT NULL DEFAULT '{}'::jsonb,
            assign_to_role VARCHAR(64) NOT NULL DEFAULT 'SALES_REP',
            priority_order INTEGER NOT NULL DEFAULT 1,
            is_active BOOLEAN NOT NULL DEFAULT true,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_crm_lead_routing_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_crm_lead_routing_org ON crm_lead_routing_rules (organization_id)",
            "CREATE INDEX ix_crm_lead_routing_tenant_created ON crm_lead_routing_rules (tenant_id, created_at DESC)",
        ],
    ),
    (
        "crm_lead_scoring_rules",
        """CREATE TABLE crm_lead_scoring_rules (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            name VARCHAR(120) NOT NULL,
            signal_key VARCHAR(80) NOT NULL,
            points_delta INTEGER NOT NULL DEFAULT 10,
            is_active BOOLEAN NOT NULL DEFAULT true,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_crm_lead_scoring_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_crm_lead_scoring_org ON crm_lead_scoring_rules (organization_id)",
            "CREATE INDEX ix_crm_lead_scoring_tenant_created ON crm_lead_scoring_rules (tenant_id, created_at DESC)",
        ],
    ),
    (
        "crm_lead_capture_forms",
        """CREATE TABLE crm_lead_capture_forms (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            name VARCHAR(120) NOT NULL,
            slug VARCHAR(120) NOT NULL,
            fields_json JSONB NOT NULL DEFAULT '[]'::jsonb,
            is_active BOOLEAN NOT NULL DEFAULT true,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_crm_lead_forms_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_crm_lead_forms_org ON crm_lead_capture_forms (organization_id)",
            "CREATE INDEX ix_crm_lead_forms_tenant_created ON crm_lead_capture_forms (tenant_id, created_at DESC)",
        ],
    ),
    (
        "customer_quotations",
        """CREATE TABLE customer_quotations (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            quote_number VARCHAR(64) NOT NULL,
            customer_email VARCHAR(255) NOT NULL,
            total_cents INTEGER NOT NULL DEFAULT 0,
            currency VARCHAR(12) NOT NULL DEFAULT 'USD',
            status VARCHAR(32) NOT NULL DEFAULT 'DRAFT',
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_cust_quotes_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_cust_quotes_org ON customer_quotations (organization_id)",
            "CREATE INDEX ix_cust_quotes_tenant_created ON customer_quotations (tenant_id, created_at DESC)",
        ],
    ),
    (
        "customer_invoices",
        """CREATE TABLE customer_invoices (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            invoice_number VARCHAR(64) NOT NULL,
            customer_email VARCHAR(255) NOT NULL,
            amount_due_cents INTEGER NOT NULL DEFAULT 0,
            currency VARCHAR(12) NOT NULL DEFAULT 'USD',
            status VARCHAR(32) NOT NULL DEFAULT 'OPEN',
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_cust_invoices_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_cust_invoices_org ON customer_invoices (organization_id)",
            "CREATE INDEX ix_cust_invoices_tenant_created ON customer_invoices (tenant_id, created_at DESC)",
        ],
    ),
    (
        "booking_widget_configs",
        """CREATE TABLE booking_widget_configs (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            widget_name VARCHAR(120) NOT NULL,
            slug VARCHAR(120) NOT NULL,
            theme_color VARCHAR(24) NOT NULL DEFAULT '#E32200',
            is_active BOOLEAN NOT NULL DEFAULT true,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_booking_widgets_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_booking_widgets_org ON booking_widget_configs (organization_id)",
            "CREATE INDEX ix_booking_widgets_tenant_created ON booking_widget_configs (tenant_id, created_at DESC)",
        ],
    ),
    (
        "calendar_sync_configs",
        """CREATE TABLE calendar_sync_configs (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            provider VARCHAR(48) NOT NULL DEFAULT 'GOOGLE_CALENDAR',
            calendar_id VARCHAR(180) NOT NULL,
            sync_direction VARCHAR(24) NOT NULL DEFAULT 'BIDIRECTIONAL',
            is_active BOOLEAN NOT NULL DEFAULT true,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_calendar_sync_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_calendar_sync_org ON calendar_sync_configs (organization_id)",
            "CREATE INDEX ix_calendar_sync_tenant_created ON calendar_sync_configs (tenant_id, created_at DESC)",
        ],
    ),
    (
        "call_queue_configs",
        """CREATE TABLE call_queue_configs (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            queue_name VARCHAR(120) NOT NULL,
            max_wait_seconds INTEGER NOT NULL DEFAULT 180,
            is_active BOOLEAN NOT NULL DEFAULT true,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_call_queues_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_call_queues_org ON call_queue_configs (organization_id)",
            "CREATE INDEX ix_call_queues_tenant_created ON call_queue_configs (tenant_id, created_at DESC)",
        ],
    ),
    (
        "callback_schedules",
        """CREATE TABLE callback_schedules (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            customer_phone_masked VARCHAR(32) NOT NULL,
            scheduled_for TIMESTAMP WITH TIME ZONE NOT NULL,
            status VARCHAR(32) NOT NULL DEFAULT 'SCHEDULED',
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_callback_sched_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_callback_sched_org ON callback_schedules (organization_id)",
            "CREATE INDEX ix_callback_sched_tenant_created ON callback_schedules (tenant_id, created_at DESC)",
        ],
    ),
    (
        "tax_rates",
        """CREATE TABLE tax_rates (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            region_code VARCHAR(24) NOT NULL,
            label VARCHAR(80) NOT NULL,
            rate_bps INTEGER NOT NULL DEFAULT 0,
            is_active BOOLEAN NOT NULL DEFAULT true,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_tax_rates_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_tax_rates_org ON tax_rates (organization_id)",
            "CREATE INDEX ix_tax_rates_tenant_created ON tax_rates (tenant_id, created_at DESC)",
        ],
    ),
    (
        "billing_refunds",
        """CREATE TABLE billing_refunds (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            invoice_id UUID NOT NULL REFERENCES customer_invoices(id) ON DELETE CASCADE,
            amount_cents INTEGER NOT NULL DEFAULT 0,
            reason VARCHAR(240) NOT NULL,
            status VARCHAR(32) NOT NULL DEFAULT 'REQUESTED',
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_billing_refunds_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_billing_refunds_org ON billing_refunds (organization_id)",
            "CREATE INDEX ix_billing_refunds_inv ON billing_refunds (invoice_id)",
            "CREATE INDEX ix_billing_refunds_tenant_created ON billing_refunds (tenant_id, created_at DESC)",
        ],
    ),
]


def upgrade() -> None:
    existing = (
        set()
        if context.is_offline_mode()
        else set(inspect(op.get_bind()).get_table_names())
    )
    for name, ddl, idx_list in _GLOBAL_TABLES:
        if name not in existing:
            op.execute(text(ddl))
            for idx_ddl in idx_list:
                op.execute(text(idx_ddl))

    for name, ddl, idx_list in _TENANT_TABLES:
        if name not in existing:
            op.execute(text(ddl))
            for idx_ddl in idx_list:
                op.execute(text(idx_ddl))
        op.execute(text(f"ALTER TABLE {name} ENABLE ROW LEVEL SECURITY"))
        op.execute(text(f"ALTER TABLE {name} FORCE ROW LEVEL SECURITY"))
        op.execute(text(f"DROP POLICY IF EXISTS tenant_isolation_policy ON {name}"))
        op.execute(
            text(
                f"CREATE POLICY tenant_isolation_policy ON {name} "
                "FOR ALL USING ("
                "tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid"
                ")"
            )
        )


def downgrade() -> None:
    for name, _, _ in reversed(_TENANT_TABLES):
        op.execute(text(f"DROP POLICY IF EXISTS tenant_isolation_policy ON {name}"))
        op.execute(text(f"DROP TABLE IF EXISTS {name} CASCADE"))
    for name, _, _ in reversed(_GLOBAL_TABLES):
        op.execute(text(f"DROP TABLE IF EXISTS {name} CASCADE"))
