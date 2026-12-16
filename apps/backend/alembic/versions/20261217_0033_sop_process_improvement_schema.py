"""SOP Process Improvement & Baserow Sync Schema (n8n-8677).

Revision ID: 20261217_0033
Revises: 20261217_0032
"""

from sqlalchemy import inspect, text

from alembic import context, op

revision = "20261217_0033"
down_revision = "20261217_0032"
branch_labels = None
depends_on = None

_TABLES = [
    (
        "sop_procedures",
        """CREATE TABLE sop_procedures (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id),
            tenant_id UUID NOT NULL,
            business_id UUID NOT NULL REFERENCES businesses(id),
            name VARCHAR(200) NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            category VARCHAR(80) NOT NULL DEFAULT 'Operations',
            status VARCHAR(24) NOT NULL DEFAULT 'ACTIVE',
            external_baserow_row_id VARCHAR(64),
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT uq_sop_procedures_org_id UNIQUE (organization_id, id),
            CONSTRAINT ck_sop_procedures_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_sop_procedures_org ON sop_procedures (organization_id)",
            "CREATE INDEX ix_sop_procedures_tenant ON sop_procedures (tenant_id)",
            "CREATE INDEX ix_sop_procedures_org_created ON sop_procedures (organization_id, created_at DESC)",
            "CREATE INDEX ix_sop_procedures_tenant_created ON sop_procedures (tenant_id, created_at DESC)",
            "CREATE INDEX ix_sop_procedures_biz_status ON sop_procedures (business_id, status)",
        ],
    ),
    (
        "sop_procedure_steps",
        """CREATE TABLE sop_procedure_steps (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id),
            tenant_id UUID NOT NULL,
            procedure_id UUID NOT NULL REFERENCES sop_procedures(id) ON DELETE CASCADE,
            step_order INTEGER NOT NULL DEFAULT 1,
            title VARCHAR(200) NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            external_baserow_row_id VARCHAR(64),
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT uq_sop_procedure_steps_org_id UNIQUE (organization_id, id),
            CONSTRAINT ck_sop_procedure_steps_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_sop_procedure_steps_org ON sop_procedure_steps (organization_id)",
            "CREATE INDEX ix_sop_procedure_steps_tenant ON sop_procedure_steps (tenant_id)",
            "CREATE INDEX ix_sop_procedure_steps_org_created ON sop_procedure_steps (organization_id, created_at DESC)",
            "CREATE INDEX ix_sop_procedure_steps_tenant_created ON sop_procedure_steps (tenant_id, created_at DESC)",
            "CREATE INDEX ix_sop_steps_proc_order ON sop_procedure_steps (procedure_id, step_order)",
        ],
    ),
    (
        "sop_task_feedback",
        """CREATE TABLE sop_task_feedback (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id),
            tenant_id UUID NOT NULL,
            business_id UUID NOT NULL REFERENCES businesses(id),
            procedure_id UUID NOT NULL REFERENCES sop_procedures(id) ON DELETE CASCADE,
            step_id UUID REFERENCES sop_procedure_steps(id) ON DELETE SET NULL,
            submitted_by_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
            employee_name VARCHAR(120) NOT NULL DEFAULT 'Team Member',
            feedback_text TEXT NOT NULL,
            processed BOOLEAN NOT NULL DEFAULT false,
            processed_at TIMESTAMP WITH TIME ZONE,
            external_baserow_row_id VARCHAR(64),
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT uq_sop_task_feedback_org_id UNIQUE (organization_id, id),
            CONSTRAINT ck_sop_task_feedback_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_sop_task_feedback_org ON sop_task_feedback (organization_id)",
            "CREATE INDEX ix_sop_task_feedback_tenant ON sop_task_feedback (tenant_id)",
            "CREATE INDEX ix_sop_task_feedback_org_created ON sop_task_feedback (organization_id, created_at DESC)",
            "CREATE INDEX ix_sop_task_feedback_tenant_created ON sop_task_feedback (tenant_id, created_at DESC)",
            "CREATE INDEX ix_sop_feedback_biz_proc ON sop_task_feedback (business_id, processed)",
        ],
    ),
    (
        "sop_improvement_suggestions",
        """CREATE TABLE sop_improvement_suggestions (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id),
            tenant_id UUID NOT NULL,
            business_id UUID NOT NULL REFERENCES businesses(id),
            procedure_id UUID NOT NULL REFERENCES sop_procedures(id) ON DELETE CASCADE,
            target_step_id UUID REFERENCES sop_procedure_steps(id) ON DELETE SET NULL,
            feedback_id UUID REFERENCES sop_task_feedback(id) ON DELETE SET NULL,
            automation_run_id UUID REFERENCES automation_runs(id) ON DELETE SET NULL,
            action_type VARCHAR(24) NOT NULL DEFAULT 'UPDATE',
            proposed_title VARCHAR(200) NOT NULL,
            proposed_description TEXT NOT NULL,
            rationale TEXT NOT NULL DEFAULT '',
            status VARCHAR(24) NOT NULL DEFAULT 'PENDING',
            reviewed_by_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
            reviewed_at TIMESTAMP WITH TIME ZONE,
            applied_at TIMESTAMP WITH TIME ZONE,
            external_baserow_row_id VARCHAR(64),
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT uq_sop_improvement_suggestions_org_id UNIQUE (organization_id, id),
            CONSTRAINT ck_sop_improvement_suggestions_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_sop_improvement_suggestions_org ON sop_improvement_suggestions (organization_id)",
            "CREATE INDEX ix_sop_improvement_suggestions_tenant ON sop_improvement_suggestions (tenant_id)",
            "CREATE INDEX ix_sop_improvement_suggestions_org_created ON sop_improvement_suggestions (organization_id, created_at DESC)",
            "CREATE INDEX ix_sop_improvement_suggestions_tenant_created ON sop_improvement_suggestions (tenant_id, created_at DESC)",
            "CREATE INDEX ix_sop_suggestions_biz_status ON sop_improvement_suggestions (business_id, status)",
        ],
    ),
    (
        "sop_baserow_connections",
        """CREATE TABLE sop_baserow_connections (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id),
            tenant_id UUID NOT NULL,
            business_id UUID NOT NULL REFERENCES businesses(id),
            base_url VARCHAR(500) NOT NULL DEFAULT 'https://api.baserow.io',
            api_token_encrypted TEXT NOT NULL,
            api_token_hint VARCHAR(32) NOT NULL DEFAULT '',
            procedures_table_id VARCHAR(64),
            steps_table_id VARCHAR(64),
            tasks_table_id VARCHAR(64),
            suggestions_table_id VARCHAR(64),
            is_enabled BOOLEAN NOT NULL DEFAULT true,
            last_synced_at TIMESTAMP WITH TIME ZONE,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT uq_sop_baserow_connections_org_id UNIQUE (organization_id, id),
            CONSTRAINT ck_sop_baserow_connections_tenant CHECK (tenant_id = organization_id),
            CONSTRAINT uq_sop_baserow_org_biz UNIQUE (organization_id, business_id)
        )""",
        [
            "CREATE INDEX ix_sop_baserow_connections_org ON sop_baserow_connections (organization_id)",
            "CREATE INDEX ix_sop_baserow_connections_tenant ON sop_baserow_connections (tenant_id)",
            "CREATE INDEX ix_sop_baserow_connections_org_created ON sop_baserow_connections (organization_id, created_at DESC)",
            "CREATE INDEX ix_sop_baserow_connections_tenant_created ON sop_baserow_connections (tenant_id, created_at DESC)",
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
