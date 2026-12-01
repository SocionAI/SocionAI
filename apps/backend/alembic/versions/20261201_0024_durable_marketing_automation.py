"""Durable Marketing Automation: additive, forced-RLS tables and event outbox.

Revision ID: 20261201_0024
Revises: 20261130_0023

DDL is frozen here; no application-model imports. Logical rollback retains data.
"""

from sqlalchemy import inspect, text

from alembic import context, op

revision = "20261201_0024"
down_revision = "20261130_0023"
branch_labels = None
depends_on = None

# Frozen creation SQL and expected columns permit a data-preserving re-upgrade.
TABLES = [
    (
        "domain_events",
        "CREATE TABLE domain_events (\n\torganization_id UUID NOT NULL, \n\ttenant_id UUID NOT NULL, \n\tevent_key VARCHAR(160) NOT NULL, \n\tevent_type VARCHAR(48) NOT NULL, \n\tbusiness_id UUID, \n\troot_event_id UUID NOT NULL, \n\tdepth INTEGER NOT NULL, \n\tpayload JSON NOT NULL, \n\tdispatched_at TIMESTAMP WITH TIME ZONE, \n\tid UUID NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE NOT NULL, \n\tupdated_at TIMESTAMP WITH TIME ZONE NOT NULL, \n\tPRIMARY KEY (id), \n\tCONSTRAINT uq_domain_events_org_id UNIQUE (organization_id, id), \n\tCONSTRAINT uq_domain_events_key UNIQUE (organization_id, event_key), \n\tCONSTRAINT ck_domain_events_tenant CHECK (tenant_id = organization_id), \n\tCONSTRAINT ck_domain_events_depth CHECK (depth >= 0 AND depth <= 8), \n\tFOREIGN KEY(organization_id) REFERENCES organizations (id), \n\tFOREIGN KEY(business_id) REFERENCES businesses (id)\n)",
        [
            "CREATE INDEX ix_domain_events_business_id ON domain_events (business_id)",
            "CREATE INDEX ix_domain_events_event_type ON domain_events (event_type)",
            "CREATE INDEX ix_domain_events_id ON domain_events (id)",
            "CREATE INDEX ix_domain_events_org_created ON domain_events (organization_id, created_at DESC)",
            "CREATE INDEX ix_domain_events_organization_id ON domain_events (organization_id)",
            "CREATE INDEX ix_domain_events_pending ON domain_events (organization_id, dispatched_at, created_at)",
            "CREATE INDEX ix_domain_events_root_event_id ON domain_events (root_event_id)",
            "CREATE INDEX ix_domain_events_tenant_created ON domain_events (tenant_id, created_at DESC)",
            "CREATE INDEX ix_domain_events_tenant_id ON domain_events (tenant_id)",
        ],
        [
            "business_id",
            "created_at",
            "depth",
            "dispatched_at",
            "event_key",
            "event_type",
            "id",
            "organization_id",
            "payload",
            "root_event_id",
            "tenant_id",
            "updated_at",
        ],
    ),
    (
        "automation_workflows",
        "CREATE TABLE automation_workflows (\n\tbusiness_id UUID NOT NULL, \n\towner_user_id UUID NOT NULL, \n\tname VARCHAR(160) NOT NULL, \n\tdescription VARCHAR(1000) NOT NULL, \n\tstatus VARCHAR(24) NOT NULL, \n\trevision INTEGER NOT NULL, \n\tactive_revision INTEGER, \n\tdraft_graph JSON NOT NULL, \n\tnext_scheduled_at TIMESTAMP WITH TIME ZONE, \n\tidempotency_key VARCHAR(128) NOT NULL, \n\tid UUID NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE NOT NULL, \n\tupdated_at TIMESTAMP WITH TIME ZONE NOT NULL, \n\torganization_id UUID NOT NULL, \n\ttenant_id UUID NOT NULL, \n\tPRIMARY KEY (id), \n\tCONSTRAINT uq_automation_workflows_org_id UNIQUE (organization_id, id), \n\tCONSTRAINT ck_automation_workflows_tenant CHECK (tenant_id = organization_id), \n\tCONSTRAINT uq_automation_workflows_key UNIQUE (organization_id, idempotency_key), \n\tFOREIGN KEY(business_id) REFERENCES businesses (id), \n\tFOREIGN KEY(owner_user_id) REFERENCES users (id), \n\tFOREIGN KEY(organization_id) REFERENCES organizations (id)\n)",
        [
            "CREATE INDEX ix_automation_workflows_business_id ON automation_workflows (business_id)",
            "CREATE INDEX ix_automation_workflows_id ON automation_workflows (id)",
            "CREATE INDEX ix_automation_workflows_next_scheduled_at ON automation_workflows (next_scheduled_at)",
            "CREATE INDEX ix_automation_workflows_org_created ON automation_workflows (organization_id, created_at DESC)",
            "CREATE INDEX ix_automation_workflows_organization_id ON automation_workflows (organization_id)",
            "CREATE INDEX ix_automation_workflows_owner_user_id ON automation_workflows (owner_user_id)",
            "CREATE INDEX ix_automation_workflows_status ON automation_workflows (status)",
            "CREATE INDEX ix_automation_workflows_tenant_created ON automation_workflows (tenant_id, created_at DESC)",
            "CREATE INDEX ix_automation_workflows_tenant_id ON automation_workflows (tenant_id)",
        ],
        [
            "active_revision",
            "business_id",
            "created_at",
            "description",
            "draft_graph",
            "id",
            "idempotency_key",
            "name",
            "next_scheduled_at",
            "organization_id",
            "owner_user_id",
            "revision",
            "status",
            "tenant_id",
            "updated_at",
        ],
    ),
    (
        "automation_versions",
        "CREATE TABLE automation_versions (\n\tworkflow_id UUID NOT NULL, \n\trevision INTEGER NOT NULL, \n\tgraph JSON NOT NULL, \n\tpublished_by_user_id UUID NOT NULL, \n\tid UUID NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE NOT NULL, \n\tupdated_at TIMESTAMP WITH TIME ZONE NOT NULL, \n\torganization_id UUID NOT NULL, \n\ttenant_id UUID NOT NULL, \n\tPRIMARY KEY (id), \n\tCONSTRAINT uq_automation_versions_org_id UNIQUE (organization_id, id), \n\tCONSTRAINT ck_automation_versions_tenant CHECK (tenant_id = organization_id), \n\tCONSTRAINT uq_automation_version_workflow_id UNIQUE (organization_id, workflow_id, id), \n\tCONSTRAINT uq_automation_version_revision UNIQUE (organization_id, workflow_id, revision), \n\tFOREIGN KEY(organization_id, workflow_id) REFERENCES automation_workflows (organization_id, id), \n\tFOREIGN KEY(published_by_user_id) REFERENCES users (id), \n\tFOREIGN KEY(organization_id) REFERENCES organizations (id)\n)",
        [
            "CREATE INDEX ix_automation_versions_id ON automation_versions (id)",
            "CREATE INDEX ix_automation_versions_org_created ON automation_versions (organization_id, created_at DESC)",
            "CREATE INDEX ix_automation_versions_organization_id ON automation_versions (organization_id)",
            "CREATE INDEX ix_automation_versions_published_by_user_id ON automation_versions (published_by_user_id)",
            "CREATE INDEX ix_automation_versions_tenant_created ON automation_versions (tenant_id, created_at DESC)",
            "CREATE INDEX ix_automation_versions_tenant_id ON automation_versions (tenant_id)",
            "CREATE INDEX ix_automation_versions_workflow_id ON automation_versions (workflow_id)",
        ],
        [
            "created_at",
            "graph",
            "id",
            "organization_id",
            "published_by_user_id",
            "revision",
            "tenant_id",
            "updated_at",
            "workflow_id",
        ],
    ),
    (
        "automation_runs",
        "CREATE TABLE automation_runs (\n\tworkflow_id UUID NOT NULL, \n\tversion_id UUID NOT NULL, \n\tevent_id UUID NOT NULL, \n\troot_event_id UUID NOT NULL, \n\tactor_user_id UUID NOT NULL, \n\tstatus VARCHAR(24) NOT NULL, \n\tcursor VARCHAR(48) NOT NULL, \n\twake_at TIMESTAMP WITH TIME ZONE, \n\tlease_token UUID, \n\tlease_until TIMESTAMP WITH TIME ZONE, \n\tstarted_at TIMESTAMP WITH TIME ZONE, \n\tcompleted_at TIMESTAMP WITH TIME ZONE, \n\terror_code VARCHAR(64), \n\tretry_count INTEGER NOT NULL, \n\tid UUID NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE NOT NULL, \n\tupdated_at TIMESTAMP WITH TIME ZONE NOT NULL, \n\torganization_id UUID NOT NULL, \n\ttenant_id UUID NOT NULL, \n\tPRIMARY KEY (id), \n\tCONSTRAINT uq_automation_runs_org_id UNIQUE (organization_id, id), \n\tCONSTRAINT ck_automation_runs_tenant CHECK (tenant_id = organization_id), \n\tCONSTRAINT uq_automation_run_root UNIQUE (organization_id, workflow_id, root_event_id), \n\tFOREIGN KEY(organization_id, workflow_id) REFERENCES automation_workflows (organization_id, id), \n\tFOREIGN KEY(organization_id, workflow_id, version_id) REFERENCES automation_versions (organization_id, workflow_id, id), \n\tFOREIGN KEY(organization_id, event_id) REFERENCES domain_events (organization_id, id), \n\tFOREIGN KEY(actor_user_id) REFERENCES users (id), \n\tFOREIGN KEY(organization_id) REFERENCES organizations (id)\n)",
        [
            "CREATE INDEX ix_automation_runs_actor_user_id ON automation_runs (actor_user_id)",
            "CREATE INDEX ix_automation_runs_due ON automation_runs (organization_id, status, wake_at)",
            "CREATE INDEX ix_automation_runs_event_id ON automation_runs (event_id)",
            "CREATE INDEX ix_automation_runs_id ON automation_runs (id)",
            "CREATE INDEX ix_automation_runs_org_created ON automation_runs (organization_id, created_at DESC)",
            "CREATE INDEX ix_automation_runs_organization_id ON automation_runs (organization_id)",
            "CREATE INDEX ix_automation_runs_root_event_id ON automation_runs (root_event_id)",
            "CREATE INDEX ix_automation_runs_status ON automation_runs (status)",
            "CREATE INDEX ix_automation_runs_tenant_created ON automation_runs (tenant_id, created_at DESC)",
            "CREATE INDEX ix_automation_runs_tenant_id ON automation_runs (tenant_id)",
            "CREATE INDEX ix_automation_runs_version_id ON automation_runs (version_id)",
            "CREATE INDEX ix_automation_runs_workflow_id ON automation_runs (workflow_id)",
        ],
        [
            "actor_user_id",
            "completed_at",
            "created_at",
            "cursor",
            "error_code",
            "event_id",
            "id",
            "lease_token",
            "lease_until",
            "organization_id",
            "retry_count",
            "root_event_id",
            "started_at",
            "status",
            "tenant_id",
            "updated_at",
            "version_id",
            "wake_at",
            "workflow_id",
        ],
    ),
    (
        "automation_steps",
        "CREATE TABLE automation_steps (\n\trun_id UUID NOT NULL, \n\tnode_id VARCHAR(48) NOT NULL, \n\tnode_type VARCHAR(24) NOT NULL, \n\tstatus VARCHAR(24) NOT NULL, \n\tattempts INTEGER NOT NULL, \n\toutput JSON NOT NULL, \n\terror_code VARCHAR(64), \n\tstarted_at TIMESTAMP WITH TIME ZONE, \n\tcompleted_at TIMESTAMP WITH TIME ZONE, \n\tid UUID NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE NOT NULL, \n\tupdated_at TIMESTAMP WITH TIME ZONE NOT NULL, \n\torganization_id UUID NOT NULL, \n\ttenant_id UUID NOT NULL, \n\tPRIMARY KEY (id), \n\tCONSTRAINT uq_automation_steps_org_id UNIQUE (organization_id, id), \n\tCONSTRAINT ck_automation_steps_tenant CHECK (tenant_id = organization_id), \n\tCONSTRAINT uq_automation_step_node UNIQUE (organization_id, run_id, node_id), \n\tFOREIGN KEY(organization_id, run_id) REFERENCES automation_runs (organization_id, id), \n\tFOREIGN KEY(organization_id) REFERENCES organizations (id)\n)",
        [
            "CREATE INDEX ix_automation_steps_id ON automation_steps (id)",
            "CREATE INDEX ix_automation_steps_org_created ON automation_steps (organization_id, created_at DESC)",
            "CREATE INDEX ix_automation_steps_organization_id ON automation_steps (organization_id)",
            "CREATE INDEX ix_automation_steps_run_id ON automation_steps (run_id)",
            "CREATE INDEX ix_automation_steps_tenant_created ON automation_steps (tenant_id, created_at DESC)",
            "CREATE INDEX ix_automation_steps_tenant_id ON automation_steps (tenant_id)",
        ],
        [
            "attempts",
            "completed_at",
            "created_at",
            "error_code",
            "id",
            "node_id",
            "node_type",
            "organization_id",
            "output",
            "run_id",
            "started_at",
            "status",
            "tenant_id",
            "updated_at",
        ],
    ),
    (
        "automation_commands",
        "CREATE TABLE automation_commands (\n\tcommand_key UUID NOT NULL, \n\trequest_hash VARCHAR(64) NOT NULL, \n\tactor_user_id UUID NOT NULL, \n\tresponse JSON NOT NULL, \n\tid UUID NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE NOT NULL, \n\tupdated_at TIMESTAMP WITH TIME ZONE NOT NULL, \n\torganization_id UUID NOT NULL, \n\ttenant_id UUID NOT NULL, \n\tPRIMARY KEY (id), \n\tCONSTRAINT uq_automation_commands_org_id UNIQUE (organization_id, id), \n\tCONSTRAINT ck_automation_commands_tenant CHECK (tenant_id = organization_id), \n\tCONSTRAINT uq_automation_command_key UNIQUE (organization_id, command_key), \n\tFOREIGN KEY(actor_user_id) REFERENCES users (id), \n\tFOREIGN KEY(organization_id) REFERENCES organizations (id)\n)",
        [
            "CREATE INDEX ix_automation_commands_actor_user_id ON automation_commands (actor_user_id)",
            "CREATE INDEX ix_automation_commands_id ON automation_commands (id)",
            "CREATE INDEX ix_automation_commands_org_created ON automation_commands (organization_id, created_at DESC)",
            "CREATE INDEX ix_automation_commands_organization_id ON automation_commands (organization_id)",
            "CREATE INDEX ix_automation_commands_tenant_created ON automation_commands (tenant_id, created_at DESC)",
            "CREATE INDEX ix_automation_commands_tenant_id ON automation_commands (tenant_id)",
        ],
        [
            "actor_user_id",
            "command_key",
            "created_at",
            "id",
            "organization_id",
            "request_hash",
            "response",
            "tenant_id",
            "updated_at",
        ],
    ),
]


def upgrade() -> None:
    """Create additive tables or verify retained tables before restoring this version."""
    offline = context.is_offline_mode()
    inspector = None if offline else inspect(op.get_bind())
    for name, create_sql, indexes, expected_columns in TABLES:
        exists = inspector is not None and inspector.has_table(name)
        if exists:
            actual = sorted(column["name"] for column in inspector.get_columns(name))
            if actual != expected_columns:
                raise RuntimeError("Retained automation schema differs from the frozen migration.")
        else:
            op.execute(create_sql)
            for index_sql in indexes:
                op.execute(index_sql)
            op.execute(f'ALTER TABLE "{name}" ENABLE ROW LEVEL SECURITY')
            op.execute(f'ALTER TABLE "{name}" FORCE ROW LEVEL SECURITY')
            op.execute(f'''CREATE POLICY automation_tenant_isolation ON "{name}"
                USING (organization_id = NULLIF(current_setting('app.current_organization_id', true), '')::uuid
                       AND tenant_id = organization_id)
                WITH CHECK (organization_id = NULLIF(current_setting('app.current_organization_id', true), '')::uuid
                            AND tenant_id = organization_id)''')
        if exists:
            # Fail closed if retained schema protections were altered while downgraded.
            row = (
                op.get_bind()
                .execute(
                    text(
                        "SELECT relrowsecurity, relforcerowsecurity FROM pg_class WHERE oid = CAST(:name AS regclass)"
                    ),
                    {"name": name},
                )
                .one()
            )
            policy_count = (
                op.get_bind()
                .execute(
                    text(
                        "SELECT count(*) FROM pg_policies WHERE schemaname=current_schema() AND tablename=:name AND policyname='automation_tenant_isolation'"
                    ),
                    {"name": name},
                )
                .scalar_one()
            )
            if not all(row) or policy_count != 1:
                raise RuntimeError("Retained automation isolation protections are missing.")
    op.execute("""CREATE OR REPLACE FUNCTION automation_versions_immutable()
        RETURNS trigger LANGUAGE plpgsql SET search_path = pg_catalog AS $$
        BEGIN
            RAISE EXCEPTION 'Published workflow versions are immutable' USING ERRCODE = '55000';
        END;
        $$""")
    op.execute("""DO $$ BEGIN
        IF NOT EXISTS (SELECT 1 FROM pg_trigger
            WHERE tgrelid = 'automation_versions'::regclass AND tgname = 'automation_versions_immutable') THEN
            CREATE TRIGGER automation_versions_immutable BEFORE UPDATE OR DELETE ON automation_versions
                FOR EACH ROW EXECUTE FUNCTION automation_versions_immutable();
        END IF;
        END $$""")


def downgrade() -> None:
    """Retain additive tables and history. Older code has no automation entry points."""
    pass
