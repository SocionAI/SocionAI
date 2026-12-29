"""Complete SocionAI Parity Models (Phase 9).

Revision ID: 20261225_0040
Revises: 20261225_0039
"""

from sqlalchemy import inspect, text

from alembic import context, op

revision = "20261225_0040"
down_revision = "20261225_0039"
branch_labels = None
depends_on = None

_GLOBAL_TABLES = [
    (
        "reference_states",
        """CREATE TABLE reference_states (
            id UUID NOT NULL PRIMARY KEY,
            country_code VARCHAR(8) NOT NULL,
            code VARCHAR(16) NOT NULL,
            name VARCHAR(120) NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL
        )""",
        ["CREATE INDEX ix_ref_states_country ON reference_states (country_code)"],
    ),
    (
        "reference_cities",
        """CREATE TABLE reference_cities (
            id UUID NOT NULL PRIMARY KEY,
            country_code VARCHAR(8) NOT NULL,
            state_code VARCHAR(16) NOT NULL,
            name VARCHAR(120) NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL
        )""",
        [
            "CREATE INDEX ix_ref_cities_country ON reference_cities (country_code)",
            "CREATE INDEX ix_ref_cities_state ON reference_cities (state_code)",
        ],
    ),
]

_TENANT_TABLES = [
    (
        "low_code_executions",
        """CREATE TABLE low_code_executions (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            component_id UUID NOT NULL REFERENCES low_code_components(id) ON DELETE CASCADE,
            status VARCHAR(32) NOT NULL DEFAULT 'COMPLETED',
            input_json JSONB NOT NULL DEFAULT '{}'::jsonb,
            output_json JSONB NOT NULL DEFAULT '{}'::jsonb,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_low_code_exec_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_low_code_exec_org ON low_code_executions (organization_id)",
            "CREATE INDEX ix_low_code_exec_comp ON low_code_executions (component_id)",
            "CREATE INDEX ix_low_code_exec_tenant_created ON low_code_executions (tenant_id, created_at DESC)",
        ],
    ),
    (
        "developer_webhooks",
        """CREATE TABLE developer_webhooks (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            app_id UUID NOT NULL REFERENCES developer_apps(id) ON DELETE CASCADE,
            target_url VARCHAR(400) NOT NULL,
            events JSONB NOT NULL DEFAULT '[]'::jsonb,
            secret_hash VARCHAR(128) NOT NULL,
            is_active BOOLEAN NOT NULL DEFAULT true,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_dev_webhooks_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_dev_webhooks_org ON developer_webhooks (organization_id)",
            "CREATE INDEX ix_dev_webhooks_app ON developer_webhooks (app_id)",
            "CREATE INDEX ix_dev_webhooks_tenant_created ON developer_webhooks (tenant_id, created_at DESC)",
        ],
    ),
    (
        "document_intelligence_records",
        """CREATE TABLE document_intelligence_records (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            document_name VARCHAR(200) NOT NULL,
            doc_category VARCHAR(64) NOT NULL DEFAULT 'CONTRACT',
            extracted_fields_json JSONB NOT NULL DEFAULT '{}'::jsonb,
            confidence_score INTEGER NOT NULL DEFAULT 95,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_doc_intel_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_doc_intel_org ON document_intelligence_records (organization_id)",
            "CREATE INDEX ix_doc_intel_tenant_created ON document_intelligence_records (tenant_id, created_at DESC)",
        ],
    ),
    (
        "customer_success_plans",
        """CREATE TABLE customer_success_plans (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            customer_email VARCHAR(255) NOT NULL,
            plan_title VARCHAR(160) NOT NULL,
            milestones_json JSONB NOT NULL DEFAULT '[]'::jsonb,
            status VARCHAR(32) NOT NULL DEFAULT 'ACTIVE',
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_cust_success_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_cust_success_org ON customer_success_plans (organization_id)",
            "CREATE INDEX ix_cust_success_tenant_created ON customer_success_plans (tenant_id, created_at DESC)",
        ],
    ),
    (
        "customer_renewal_upsells",
        """CREATE TABLE customer_renewal_upsells (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            customer_email VARCHAR(255) NOT NULL,
            opportunity_type VARCHAR(32) NOT NULL DEFAULT 'RENEWAL',
            estimated_arr_cents INTEGER NOT NULL DEFAULT 0,
            status VARCHAR(32) NOT NULL DEFAULT 'OPEN',
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_cust_renewal_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_cust_renewal_org ON customer_renewal_upsells (organization_id)",
            "CREATE INDEX ix_cust_renewal_tenant_created ON customer_renewal_upsells (tenant_id, created_at DESC)",
        ],
    ),
    (
        "crm_documents",
        """CREATE TABLE crm_documents (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            title VARCHAR(200) NOT NULL,
            file_url VARCHAR(400) NOT NULL,
            doc_type VARCHAR(48) NOT NULL DEFAULT 'PROPOSAL',
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_crm_docs_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_crm_docs_org ON crm_documents (organization_id)",
            "CREATE INDEX ix_crm_docs_tenant_created ON crm_documents (tenant_id, created_at DESC)",
        ],
    ),
    (
        "meeting_integration_configs",
        """CREATE TABLE meeting_integration_configs (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            provider VARCHAR(48) NOT NULL DEFAULT 'ZOOM',
            account_email VARCHAR(255) NOT NULL,
            is_active BOOLEAN NOT NULL DEFAULT true,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_meeting_cfg_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_meeting_cfg_org ON meeting_integration_configs (organization_id)",
            "CREATE INDEX ix_meeting_cfg_tenant_created ON meeting_integration_configs (tenant_id, created_at DESC)",
        ],
    ),
    (
        "inbox_provider_configs",
        """CREATE TABLE inbox_provider_configs (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            provider VARCHAR(48) NOT NULL DEFAULT 'IMAP_SMTP',
            channel_address VARCHAR(255) NOT NULL,
            is_active BOOLEAN NOT NULL DEFAULT true,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_inbox_prov_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_inbox_prov_org ON inbox_provider_configs (organization_id)",
            "CREATE INDEX ix_inbox_prov_tenant_created ON inbox_provider_configs (tenant_id, created_at DESC)",
        ],
    ),
    (
        "conversation_merge_logs",
        """CREATE TABLE conversation_merge_logs (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            source_thread_id VARCHAR(120) NOT NULL,
            target_thread_id VARCHAR(120) NOT NULL,
            merged_by_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_conv_merge_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_conv_merge_org ON conversation_merge_logs (organization_id)",
            "CREATE INDEX ix_conv_merge_tenant_created ON conversation_merge_logs (tenant_id, created_at DESC)",
        ],
    ),
    (
        "enterprise_licenses",
        """CREATE TABLE enterprise_licenses (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            license_key_hash VARCHAR(128) NOT NULL,
            seat_limit INTEGER NOT NULL DEFAULT 25,
            status VARCHAR(32) NOT NULL DEFAULT 'ACTIVE',
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_ent_licenses_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_ent_licenses_org ON enterprise_licenses (organization_id)",
            "CREATE INDEX ix_ent_licenses_tenant_created ON enterprise_licenses (tenant_id, created_at DESC)",
        ],
    ),
    (
        "license_activations",
        """CREATE TABLE license_activations (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            license_id UUID NOT NULL REFERENCES enterprise_licenses(id) ON DELETE CASCADE,
            activated_node VARCHAR(120) NOT NULL,
            status VARCHAR(32) NOT NULL DEFAULT 'ACTIVATED',
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_lic_act_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_lic_act_org ON license_activations (organization_id)",
            "CREATE INDEX ix_lic_act_lic ON license_activations (license_id)",
            "CREATE INDEX ix_lic_act_tenant_created ON license_activations (tenant_id, created_at DESC)",
        ],
    ),
    (
        "tax_rules",
        """CREATE TABLE tax_rules (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            name VARCHAR(120) NOT NULL,
            country_code VARCHAR(8) NOT NULL DEFAULT 'US',
            priority INTEGER NOT NULL DEFAULT 1,
            is_active BOOLEAN NOT NULL DEFAULT true,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_tax_rules_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_tax_rules_org ON tax_rules (organization_id)",
            "CREATE INDEX ix_tax_rules_tenant_created ON tax_rules (tenant_id, created_at DESC)",
        ],
    ),
    (
        "tax_exemptions",
        """CREATE TABLE tax_exemptions (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            certificate_ref VARCHAR(120) NOT NULL,
            region_code VARCHAR(24) NOT NULL,
            status VARCHAR(32) NOT NULL DEFAULT 'VERIFIED',
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_tax_exempt_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_tax_exempt_org ON tax_exemptions (organization_id)",
            "CREATE INDEX ix_tax_exempt_tenant_created ON tax_exemptions (tenant_id, created_at DESC)",
        ],
    ),
    (
        "saved_payment_methods",
        """CREATE TABLE saved_payment_methods (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            brand VARCHAR(32) NOT NULL DEFAULT 'VISA',
            last4 VARCHAR(4) NOT NULL,
            exp_month INTEGER NOT NULL,
            exp_year INTEGER NOT NULL,
            is_default BOOLEAN NOT NULL DEFAULT true,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_saved_pm_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_saved_pm_org ON saved_payment_methods (organization_id)",
            "CREATE INDEX ix_saved_pm_tenant_created ON saved_payment_methods (tenant_id, created_at DESC)",
        ],
    ),
    (
        "payment_gateway_configs",
        """CREATE TABLE payment_gateway_configs (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            provider VARCHAR(48) NOT NULL DEFAULT 'STRIPE',
            mode VARCHAR(24) NOT NULL DEFAULT 'SANDBOX',
            is_active BOOLEAN NOT NULL DEFAULT true,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_pay_gw_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_pay_gw_org ON payment_gateway_configs (organization_id)",
            "CREATE INDEX ix_pay_gw_tenant_created ON payment_gateway_configs (tenant_id, created_at DESC)",
        ],
    ),
    (
        "registration_configs",
        """CREATE TABLE registration_configs (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            allow_self_signup BOOLEAN NOT NULL DEFAULT true,
            require_email_otp BOOLEAN NOT NULL DEFAULT true,
            require_captcha BOOLEAN NOT NULL DEFAULT true,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_reg_cfg_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_reg_cfg_org ON registration_configs (organization_id)",
            "CREATE INDEX ix_reg_cfg_tenant_created ON registration_configs (tenant_id, created_at DESC)",
        ],
    ),
    (
        "upgrade_requests",
        """CREATE TABLE upgrade_requests (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            requested_tier VARCHAR(48) NOT NULL,
            notes VARCHAR(300) NOT NULL DEFAULT '',
            status VARCHAR(32) NOT NULL DEFAULT 'PENDING',
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_upgrade_req_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_upgrade_req_org ON upgrade_requests (organization_id)",
            "CREATE INDEX ix_upgrade_req_tenant_created ON upgrade_requests (tenant_id, created_at DESC)",
        ],
    ),
    (
        "iot_device_telemetry",
        """CREATE TABLE iot_device_telemetry (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            device_id VARCHAR(120) NOT NULL,
            metric_name VARCHAR(80) NOT NULL,
            metric_value VARCHAR(120) NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_iot_tel_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_iot_tel_org ON iot_device_telemetry (organization_id)",
            "CREATE INDEX ix_iot_tel_tenant_created ON iot_device_telemetry (tenant_id, created_at DESC)",
        ],
    ),
    (
        "blockchain_audit_records",
        """CREATE TABLE blockchain_audit_records (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            entity_type VARCHAR(64) NOT NULL,
            payload_sha256 VARCHAR(64) NOT NULL,
            chain_anchor_ref VARCHAR(160) NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_bc_audit_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_bc_audit_org ON blockchain_audit_records (organization_id)",
            "CREATE INDEX ix_bc_audit_tenant_created ON blockchain_audit_records (tenant_id, created_at DESC)",
        ],
    ),
    (
        "digital_twin_simulations",
        """CREATE TABLE digital_twin_simulations (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            scenario_name VARCHAR(160) NOT NULL,
            parameters_json JSONB NOT NULL DEFAULT '{}'::jsonb,
            outcome_summary VARCHAR(400) NOT NULL DEFAULT 'SIMULATED',
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_dt_sim_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_dt_sim_org ON digital_twin_simulations (organization_id)",
            "CREATE INDEX ix_dt_sim_tenant_created ON digital_twin_simulations (tenant_id, created_at DESC)",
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
