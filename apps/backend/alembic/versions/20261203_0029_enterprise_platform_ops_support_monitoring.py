"""Enterprise Platform Administration, Support, Monitoring & Operations Schema.

Revision ID: 20261203_0029
Revises: 20261203_0028
"""

from sqlalchemy import inspect, text

from alembic import context, op

revision = "20261203_0029"
down_revision = "20261203_0028"
branch_labels = None
depends_on = None


GLOBAL_TABLES = [
    (
        "platform_service_health_history",
        """CREATE TABLE platform_service_health_history (
            environment_key VARCHAR(16) NOT NULL,
            service_key VARCHAR(64) NOT NULL,
            service_name VARCHAR(120) NOT NULL,
            status VARCHAR(24) NOT NULL DEFAULT 'UNAVAILABLE',
            response_time_ms DOUBLE PRECISION,
            error_rate_pct DOUBLE PRECISION,
            details_json JSON NOT NULL DEFAULT '{}'::json,
            checked_at TIMESTAMP WITH TIME ZONE NOT NULL,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            PRIMARY KEY (id)
        )""",
        [
            "CREATE INDEX ix_svc_health_env ON platform_service_health_history (environment_key)",
            "CREATE INDEX ix_svc_health_key ON platform_service_health_history (service_key)",
            "CREATE INDEX ix_svc_health_status ON platform_service_health_history (status)",
            "CREATE INDEX ix_svc_health_key_checked ON platform_service_health_history (service_key, checked_at DESC)",
            "CREATE INDEX ix_svc_health_env_checked ON platform_service_health_history (environment_key, checked_at DESC)",
        ],
    ),
    (
        "platform_apm_metrics",
        """CREATE TABLE platform_apm_metrics (
            environment_key VARCHAR(16) NOT NULL,
            application VARCHAR(48) NOT NULL,
            service_key VARCHAR(64) NOT NULL,
            endpoint VARCHAR(255) NOT NULL,
            http_method VARCHAR(16),
            status_code INTEGER,
            error_category VARCHAR(64),
            duration_ms DOUBLE PRECISION NOT NULL DEFAULT 0.0,
            recorded_at TIMESTAMP WITH TIME ZONE NOT NULL,
            metadata_json JSON NOT NULL DEFAULT '{}'::json,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            PRIMARY KEY (id)
        )""",
        [
            "CREATE INDEX ix_apm_env ON platform_apm_metrics (environment_key)",
            "CREATE INDEX ix_apm_app ON platform_apm_metrics (application)",
            "CREATE INDEX ix_apm_svc ON platform_apm_metrics (service_key)",
            "CREATE INDEX ix_apm_ep ON platform_apm_metrics (endpoint)",
            "CREATE INDEX ix_apm_sc ON platform_apm_metrics (status_code)",
            "CREATE INDEX ix_apm_errcat ON platform_apm_metrics (error_category)",
            "CREATE INDEX ix_apm_env_recorded ON platform_apm_metrics (environment_key, recorded_at DESC)",
            "CREATE INDEX ix_apm_service_recorded ON platform_apm_metrics (service_key, recorded_at DESC)",
        ],
    ),
    (
        "platform_operational_logs",
        """CREATE TABLE platform_operational_logs (
            environment_key VARCHAR(16) NOT NULL,
            log_category VARCHAR(32) NOT NULL DEFAULT 'APP',
            severity VARCHAR(16) NOT NULL DEFAULT 'INFO',
            service_key VARCHAR(64) NOT NULL,
            correlation_id VARCHAR(120),
            request_id VARCHAR(120),
            error_group_key VARCHAR(120),
            message TEXT NOT NULL,
            context_json JSON NOT NULL DEFAULT '{}'::json,
            recorded_at TIMESTAMP WITH TIME ZONE NOT NULL,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            PRIMARY KEY (id)
        )""",
        [
            "CREATE INDEX ix_oplog_env ON platform_operational_logs (environment_key)",
            "CREATE INDEX ix_oplog_cat ON platform_operational_logs (log_category)",
            "CREATE INDEX ix_oplog_sev ON platform_operational_logs (severity)",
            "CREATE INDEX ix_oplog_svc ON platform_operational_logs (service_key)",
            "CREATE INDEX ix_oplog_corr ON platform_operational_logs (correlation_id)",
            "CREATE INDEX ix_oplog_req ON platform_operational_logs (request_id)",
            "CREATE INDEX ix_oplog_errgrp ON platform_operational_logs (error_group_key)",
            "CREATE INDEX ix_oplog_env_recorded ON platform_operational_logs (environment_key, recorded_at DESC)",
            "CREATE INDEX ix_oplog_cat_sev ON platform_operational_logs (log_category, severity, recorded_at DESC)",
        ],
    ),
    (
        "platform_alert_rules",
        """CREATE TABLE platform_alert_rules (
            environment_key VARCHAR(16) NOT NULL,
            rule_key VARCHAR(80) NOT NULL,
            name VARCHAR(160) NOT NULL,
            category VARCHAR(48) NOT NULL,
            condition_type VARCHAR(64) NOT NULL,
            threshold_value DOUBLE PRECISION NOT NULL DEFAULT 1.0,
            window_seconds INTEGER NOT NULL DEFAULT 300,
            severity VARCHAR(24) NOT NULL DEFAULT 'WARNING',
            cooldown_seconds INTEGER NOT NULL DEFAULT 900,
            channels_json JSON NOT NULL DEFAULT '[]'::json,
            escalation_minutes INTEGER NOT NULL DEFAULT 30,
            is_enabled BOOLEAN NOT NULL DEFAULT true,
            updated_by_user_id UUID,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            PRIMARY KEY (id),
            CONSTRAINT uq_alert_rule_key_env UNIQUE (rule_key, environment_key),
            FOREIGN KEY (updated_by_user_id) REFERENCES users (id) ON DELETE SET NULL
        )""",
        [
            "CREATE INDEX ix_alert_rules_env ON platform_alert_rules (environment_key)",
            "CREATE INDEX ix_alert_rules_key ON platform_alert_rules (rule_key)",
            "CREATE INDEX ix_alert_rules_cat ON platform_alert_rules (category)",
            "CREATE INDEX ix_alert_rules_uid ON platform_alert_rules (updated_by_user_id)",
        ],
    ),
    (
        "platform_alert_notifications",
        """CREATE TABLE platform_alert_notifications (
            alert_id UUID NOT NULL,
            channel VARCHAR(32) NOT NULL,
            recipient VARCHAR(255) NOT NULL,
            status VARCHAR(24) NOT NULL DEFAULT 'SENT',
            error_message TEXT,
            sent_at TIMESTAMP WITH TIME ZONE NOT NULL,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            PRIMARY KEY (id),
            FOREIGN KEY (alert_id) REFERENCES platform_monitoring_alerts (id) ON DELETE CASCADE
        )""",
        [
            "CREATE INDEX ix_alert_notif_alert ON platform_alert_notifications (alert_id)",
            "CREATE INDEX ix_alert_notif_alert_sent ON platform_alert_notifications (alert_id, sent_at DESC)",
        ],
    ),
    (
        "platform_incidents",
        """CREATE TABLE platform_incidents (
            incident_number VARCHAR(32) NOT NULL,
            environment_key VARCHAR(16) NOT NULL,
            title VARCHAR(200) NOT NULL,
            category VARCHAR(48) NOT NULL DEFAULT 'API_FAILURE',
            severity VARCHAR(24) NOT NULL DEFAULT 'SEV3_MEDIUM',
            priority VARCHAR(24) NOT NULL DEFAULT 'NORMAL',
            status VARCHAR(32) NOT NULL DEFAULT 'DETECTED',
            affected_services_json JSON NOT NULL DEFAULT '[]'::json,
            dedup_key VARCHAR(120),
            owner_user_id UUID,
            assigned_to_user_id UUID,
            source_alert_id UUID,
            summary TEXT NOT NULL DEFAULT '',
            root_cause_analysis TEXT,
            resolution_notes TEXT,
            post_incident_report TEXT,
            is_customer_visible BOOLEAN NOT NULL DEFAULT false,
            customer_summary TEXT,
            detected_at TIMESTAMP WITH TIME ZONE NOT NULL,
            acknowledged_at TIMESTAMP WITH TIME ZONE,
            resolved_at TIMESTAMP WITH TIME ZONE,
            closed_at TIMESTAMP WITH TIME ZONE,
            is_deleted BOOLEAN NOT NULL DEFAULT false,
            deleted_at TIMESTAMP WITH TIME ZONE,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            PRIMARY KEY (id),
            CONSTRAINT uq_platform_incident_num UNIQUE (incident_number),
            FOREIGN KEY (owner_user_id) REFERENCES users (id) ON DELETE SET NULL,
            FOREIGN KEY (assigned_to_user_id) REFERENCES users (id) ON DELETE SET NULL,
            FOREIGN KEY (source_alert_id) REFERENCES platform_monitoring_alerts (id) ON DELETE SET NULL
        )""",
        [
            "CREATE INDEX ix_inc_num ON platform_incidents (incident_number)",
            "CREATE INDEX ix_inc_env ON platform_incidents (environment_key)",
            "CREATE INDEX ix_inc_cat ON platform_incidents (category)",
            "CREATE INDEX ix_inc_sev ON platform_incidents (severity)",
            "CREATE INDEX ix_inc_status ON platform_incidents (status)",
            "CREATE INDEX ix_inc_dedup_key ON platform_incidents (dedup_key)",
            "CREATE INDEX ix_inc_owner ON platform_incidents (owner_user_id)",
            "CREATE INDEX ix_inc_assigned ON platform_incidents (assigned_to_user_id)",
            "CREATE INDEX ix_inc_alert ON platform_incidents (source_alert_id)",
            "CREATE INDEX ix_incident_env_created ON platform_incidents (environment_key, created_at DESC)",
            "CREATE INDEX ix_incident_dedup ON platform_incidents (dedup_key, status)",
        ],
    ),
    (
        "platform_incident_updates",
        """CREATE TABLE platform_incident_updates (
            incident_id UUID NOT NULL,
            actor_user_id UUID,
            update_type VARCHAR(32) NOT NULL DEFAULT 'COMMENT',
            status_snapshot VARCHAR(32) NOT NULL,
            body TEXT NOT NULL,
            is_internal BOOLEAN NOT NULL DEFAULT true,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            PRIMARY KEY (id),
            FOREIGN KEY (incident_id) REFERENCES platform_incidents (id) ON DELETE CASCADE,
            FOREIGN KEY (actor_user_id) REFERENCES users (id) ON DELETE SET NULL
        )""",
        [
            "CREATE INDEX ix_inc_upd_inc ON platform_incident_updates (incident_id)",
            "CREATE INDEX ix_inc_upd_actor ON platform_incident_updates (actor_user_id)",
            "CREATE INDEX ix_inc_upd_incident_created ON platform_incident_updates (incident_id, created_at DESC)",
        ],
    ),
    (
        "platform_job_executions",
        """CREATE TABLE platform_job_executions (
            task_id VARCHAR(120) NOT NULL,
            task_name VARCHAR(200) NOT NULL,
            queue_name VARCHAR(64) NOT NULL DEFAULT 'default',
            environment_key VARCHAR(16) NOT NULL DEFAULT 'DEV',
            status VARCHAR(24) NOT NULL DEFAULT 'QUEUED',
            organization_id UUID,
            module_name VARCHAR(64) NOT NULL DEFAULT 'core',
            retry_count INTEGER NOT NULL DEFAULT 0,
            duration_ms DOUBLE PRECISION,
            error_summary TEXT,
            safe_metadata_json JSON NOT NULL DEFAULT '{}'::json,
            queued_at TIMESTAMP WITH TIME ZONE NOT NULL,
            started_at TIMESTAMP WITH TIME ZONE,
            completed_at TIMESTAMP WITH TIME ZONE,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            PRIMARY KEY (id),
            CONSTRAINT uq_job_exec_task_id UNIQUE (task_id),
            FOREIGN KEY (organization_id) REFERENCES organizations (id) ON DELETE SET NULL
        )""",
        [
            "CREATE INDEX ix_job_exec_tid ON platform_job_executions (task_id)",
            "CREATE INDEX ix_job_exec_tname ON platform_job_executions (task_name)",
            "CREATE INDEX ix_job_exec_queue ON platform_job_executions (queue_name)",
            "CREATE INDEX ix_job_exec_env ON platform_job_executions (environment_key)",
            "CREATE INDEX ix_job_exec_status ON platform_job_executions (status)",
            "CREATE INDEX ix_job_exec_org ON platform_job_executions (organization_id)",
            "CREATE INDEX ix_job_exec_mod ON platform_job_executions (module_name)",
            "CREATE INDEX ix_job_exec_status_created ON platform_job_executions (status, created_at DESC)",
            "CREATE INDEX ix_job_exec_queue_created ON platform_job_executions (queue_name, created_at DESC)",
        ],
    ),
    (
        "platform_security_events",
        """CREATE TABLE platform_security_events (
            environment_key VARCHAR(16) NOT NULL,
            event_type VARCHAR(64) NOT NULL,
            severity VARCHAR(24) NOT NULL DEFAULT 'MEDIUM',
            actor_user_id UUID,
            target_user_id UUID,
            organization_id UUID,
            ip_address VARCHAR(64),
            user_agent VARCHAR(255),
            details_json JSON NOT NULL DEFAULT '{}'::json,
            related_incident_id UUID,
            recorded_at TIMESTAMP WITH TIME ZONE NOT NULL,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            PRIMARY KEY (id),
            FOREIGN KEY (actor_user_id) REFERENCES users (id) ON DELETE SET NULL,
            FOREIGN KEY (target_user_id) REFERENCES users (id) ON DELETE SET NULL,
            FOREIGN KEY (organization_id) REFERENCES organizations (id) ON DELETE SET NULL,
            FOREIGN KEY (related_incident_id) REFERENCES platform_incidents (id) ON DELETE SET NULL
        )""",
        [
            "CREATE INDEX ix_sec_evt_env ON platform_security_events (environment_key)",
            "CREATE INDEX ix_sec_evt_type ON platform_security_events (event_type)",
            "CREATE INDEX ix_sec_evt_sev ON platform_security_events (severity)",
            "CREATE INDEX ix_sec_evt_actor ON platform_security_events (actor_user_id)",
            "CREATE INDEX ix_sec_evt_target ON platform_security_events (target_user_id)",
            "CREATE INDEX ix_sec_evt_org ON platform_security_events (organization_id)",
            "CREATE INDEX ix_sec_evt_inc ON platform_security_events (related_incident_id)",
            "CREATE INDEX ix_sec_evt_env_recorded ON platform_security_events (environment_key, recorded_at DESC)",
            "CREATE INDEX ix_sec_evt_type_sev ON platform_security_events (event_type, severity, recorded_at DESC)",
        ],
    ),
    (
        "platform_sla_policies",
        """CREATE TABLE platform_sla_policies (
            policy_key VARCHAR(64) NOT NULL,
            name VARCHAR(160) NOT NULL,
            priority VARCHAR(24) NOT NULL,
            first_response_minutes INTEGER NOT NULL DEFAULT 60,
            resolution_minutes INTEGER NOT NULL DEFAULT 480,
            business_hours_only BOOLEAN NOT NULL DEFAULT true,
            business_start_hour INTEGER NOT NULL DEFAULT 9,
            business_end_hour INTEGER NOT NULL DEFAULT 18,
            timezone VARCHAR(64) NOT NULL DEFAULT 'UTC',
            holidays_json JSON NOT NULL DEFAULT '[]'::json,
            is_active BOOLEAN NOT NULL DEFAULT true,
            updated_by_user_id UUID,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            PRIMARY KEY (id),
            CONSTRAINT uq_sla_policy_key UNIQUE (policy_key),
            FOREIGN KEY (updated_by_user_id) REFERENCES users (id) ON DELETE SET NULL
        )""",
        [
            "CREATE INDEX ix_sla_policy_key ON platform_sla_policies (policy_key)",
            "CREATE INDEX ix_sla_policy_prio ON platform_sla_policies (priority)",
            "CREATE INDEX ix_sla_policy_uid ON platform_sla_policies (updated_by_user_id)",
        ],
    ),
    (
        "platform_restore_records",
        """CREATE TABLE platform_restore_records (
            environment_key VARCHAR(16) NOT NULL,
            backup_id UUID NOT NULL,
            requested_by_user_id UUID,
            approved_by_user_id UUID,
            status VARCHAR(24) NOT NULL DEFAULT 'REQUESTED',
            confirmation_phrase_verified BOOLEAN NOT NULL DEFAULT false,
            verification_notes TEXT,
            steps_log_json JSON NOT NULL DEFAULT '[]'::json,
            started_at TIMESTAMP WITH TIME ZONE NOT NULL,
            completed_at TIMESTAMP WITH TIME ZONE,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            PRIMARY KEY (id),
            FOREIGN KEY (backup_id) REFERENCES platform_backup_records (id) ON DELETE CASCADE,
            FOREIGN KEY (requested_by_user_id) REFERENCES users (id) ON DELETE SET NULL,
            FOREIGN KEY (approved_by_user_id) REFERENCES users (id) ON DELETE SET NULL
        )""",
        [
            "CREATE INDEX ix_restore_env ON platform_restore_records (environment_key)",
            "CREATE INDEX ix_restore_backup ON platform_restore_records (backup_id)",
            "CREATE INDEX ix_restore_req_uid ON platform_restore_records (requested_by_user_id)",
            "CREATE INDEX ix_restore_app_uid ON platform_restore_records (approved_by_user_id)",
            "CREATE INDEX ix_restore_status ON platform_restore_records (status)",
            "CREATE INDEX ix_restore_env_created ON platform_restore_records (environment_key, created_at DESC)",
        ],
    ),
    (
        "platform_operational_configs",
        """CREATE TABLE platform_operational_configs (
            config_key VARCHAR(80) NOT NULL,
            environment_key VARCHAR(16) NOT NULL,
            category VARCHAR(48) NOT NULL DEFAULT 'MONITORING',
            value_json JSON NOT NULL DEFAULT '{}'::json,
            description TEXT,
            is_runtime_safe BOOLEAN NOT NULL DEFAULT true,
            updated_by_user_id UUID,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            PRIMARY KEY (id),
            CONSTRAINT uq_op_config_key_env UNIQUE (config_key, environment_key),
            FOREIGN KEY (updated_by_user_id) REFERENCES users (id) ON DELETE SET NULL
        )""",
        [
            "CREATE INDEX ix_op_cfg_key ON platform_operational_configs (config_key)",
            "CREATE INDEX ix_op_cfg_env ON platform_operational_configs (environment_key)",
            "CREATE INDEX ix_op_cfg_cat ON platform_operational_configs (category)",
            "CREATE INDEX ix_op_cfg_uid ON platform_operational_configs (updated_by_user_id)",
        ],
    ),
    (
        "platform_maintenance_announcements",
        """CREATE TABLE platform_maintenance_announcements (
            environment_key VARCHAR(16) NOT NULL,
            title VARCHAR(200) NOT NULL,
            message TEXT NOT NULL,
            status VARCHAR(24) NOT NULL DEFAULT 'SCHEDULED',
            affected_services_json JSON NOT NULL DEFAULT '[]'::json,
            scheduled_start_at TIMESTAMP WITH TIME ZONE NOT NULL,
            scheduled_end_at TIMESTAMP WITH TIME ZONE NOT NULL,
            is_public BOOLEAN NOT NULL DEFAULT true,
            created_by_user_id UUID,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            PRIMARY KEY (id),
            FOREIGN KEY (created_by_user_id) REFERENCES users (id) ON DELETE SET NULL
        )""",
        [
            "CREATE INDEX ix_maint_env ON platform_maintenance_announcements (environment_key)",
            "CREATE INDEX ix_maint_status ON platform_maintenance_announcements (status)",
            "CREATE INDEX ix_maint_uid ON platform_maintenance_announcements (created_by_user_id)",
            "CREATE INDEX ix_maint_env_start ON platform_maintenance_announcements (environment_key, scheduled_start_at DESC)",
        ],
    ),
]


TENANT_TABLES = [
    (
        "platform_support_comments",
        """CREATE TABLE platform_support_comments (
            organization_id UUID NOT NULL,
            ticket_id UUID NOT NULL,
            author_user_id UUID,
            author_role VARCHAR(48) NOT NULL DEFAULT 'CUSTOMER',
            is_internal BOOLEAN NOT NULL DEFAULT false,
            body TEXT NOT NULL,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            PRIMARY KEY (id),
            FOREIGN KEY (organization_id) REFERENCES organizations (id) ON DELETE CASCADE,
            FOREIGN KEY (ticket_id) REFERENCES platform_support_tickets (id) ON DELETE CASCADE,
            FOREIGN KEY (author_user_id) REFERENCES users (id) ON DELETE SET NULL
        )""",
        [
            "CREATE INDEX ix_sup_comm_org ON platform_support_comments (organization_id)",
            "CREATE INDEX ix_sup_comm_tkt ON platform_support_comments (ticket_id)",
            "CREATE INDEX ix_sup_comm_uid ON platform_support_comments (author_user_id)",
            "CREATE INDEX ix_sup_comm_int ON platform_support_comments (is_internal)",
            "CREATE INDEX ix_sup_comm_org_created ON platform_support_comments (organization_id, created_at DESC)",
            "CREATE INDEX ix_sup_comm_ticket_created ON platform_support_comments (ticket_id, created_at)",
        ],
    ),
    (
        "platform_support_attachments",
        """CREATE TABLE platform_support_attachments (
            organization_id UUID NOT NULL,
            ticket_id UUID NOT NULL,
            uploaded_by_user_id UUID,
            filename VARCHAR(255) NOT NULL,
            content_type VARCHAR(120) NOT NULL,
            file_size_bytes BIGINT NOT NULL DEFAULT 0,
            sha256_digest VARCHAR(128) NOT NULL,
            s3_key VARCHAR(500) NOT NULL,
            scan_status VARCHAR(48) NOT NULL DEFAULT 'SCAN_SKIPPED_UNCONFIGURED',
            is_internal BOOLEAN NOT NULL DEFAULT false,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            PRIMARY KEY (id),
            FOREIGN KEY (organization_id) REFERENCES organizations (id) ON DELETE CASCADE,
            FOREIGN KEY (ticket_id) REFERENCES platform_support_tickets (id) ON DELETE CASCADE,
            FOREIGN KEY (uploaded_by_user_id) REFERENCES users (id) ON DELETE SET NULL
        )""",
        [
            "CREATE INDEX ix_sup_att_org ON platform_support_attachments (organization_id)",
            "CREATE INDEX ix_sup_att_tkt ON platform_support_attachments (ticket_id)",
            "CREATE INDEX ix_sup_att_uid ON platform_support_attachments (uploaded_by_user_id)",
            "CREATE INDEX ix_sup_att_org_created ON platform_support_attachments (organization_id, created_at DESC)",
        ],
    ),
    (
        "platform_sla_events",
        """CREATE TABLE platform_sla_events (
            organization_id UUID NOT NULL,
            ticket_id UUID NOT NULL,
            sla_policy_id UUID,
            event_type VARCHAR(48) NOT NULL,
            target_due_at TIMESTAMP WITH TIME ZONE,
            actual_at TIMESTAMP WITH TIME ZONE,
            elapsed_minutes DOUBLE PRECISION,
            is_breached BOOLEAN NOT NULL DEFAULT false,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            PRIMARY KEY (id),
            FOREIGN KEY (organization_id) REFERENCES organizations (id) ON DELETE CASCADE,
            FOREIGN KEY (ticket_id) REFERENCES platform_support_tickets (id) ON DELETE CASCADE,
            FOREIGN KEY (sla_policy_id) REFERENCES platform_sla_policies (id) ON DELETE SET NULL
        )""",
        [
            "CREATE INDEX ix_sla_evt_org ON platform_sla_events (organization_id)",
            "CREATE INDEX ix_sla_evt_tkt ON platform_sla_events (ticket_id)",
            "CREATE INDEX ix_sla_evt_pol ON platform_sla_events (sla_policy_id)",
            "CREATE INDEX ix_sla_evt_type ON platform_sla_events (event_type)",
            "CREATE INDEX ix_sla_evt_breach ON platform_sla_events (is_breached)",
            "CREATE INDEX ix_sla_evt_org_created ON platform_sla_events (organization_id, created_at DESC)",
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

    # 1. Identity security columns on users
    user_cols = [
        (
            "token_version",
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS token_version INTEGER NOT NULL DEFAULT 1",
        ),
        (
            "force_password_reset",
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS force_password_reset BOOLEAN NOT NULL DEFAULT false",
        ),
        (
            "failed_login_attempts",
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS failed_login_attempts INTEGER NOT NULL DEFAULT 0",
        ),
        (
            "locked_until",
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS locked_until TIMESTAMP WITH TIME ZONE",
        ),
    ]
    for col_name, ddl in user_cols:
        if insp is None or not _column_exists(insp, "users", col_name):
            op.execute(text(ddl))

    # 2. Global tables
    for table_name, ddl, indexes in GLOBAL_TABLES:
        if table_name not in existing_tables:
            op.execute(text(ddl))
            for idx_sql in indexes:
                op.execute(text(idx_sql))

    # 3. Extend platform_support_tickets additively
    ticket_cols = [
        (
            "related_module",
            "ALTER TABLE platform_support_tickets ADD COLUMN IF NOT EXISTS related_module VARCHAR(64)",
        ),
        (
            "related_incident_id",
            "ALTER TABLE platform_support_tickets ADD COLUMN IF NOT EXISTS related_incident_id UUID REFERENCES platform_incidents(id) ON DELETE SET NULL",
        ),
        (
            "sla_policy_id",
            "ALTER TABLE platform_support_tickets ADD COLUMN IF NOT EXISTS sla_policy_id UUID REFERENCES platform_sla_policies(id) ON DELETE SET NULL",
        ),
        (
            "first_responded_at",
            "ALTER TABLE platform_support_tickets ADD COLUMN IF NOT EXISTS first_responded_at TIMESTAMP WITH TIME ZONE",
        ),
        (
            "resolved_at",
            "ALTER TABLE platform_support_tickets ADD COLUMN IF NOT EXISTS resolved_at TIMESTAMP WITH TIME ZONE",
        ),
        (
            "closed_at",
            "ALTER TABLE platform_support_tickets ADD COLUMN IF NOT EXISTS closed_at TIMESTAMP WITH TIME ZONE",
        ),
        (
            "reopened_count",
            "ALTER TABLE platform_support_tickets ADD COLUMN IF NOT EXISTS reopened_count INTEGER NOT NULL DEFAULT 0",
        ),
        (
            "satisfaction_rating",
            "ALTER TABLE platform_support_tickets ADD COLUMN IF NOT EXISTS satisfaction_rating INTEGER",
        ),
    ]
    for col_name, ddl in ticket_cols:
        if insp is None or not _column_exists(insp, "platform_support_tickets", col_name):
            op.execute(text(ddl))

    op.execute(
        text(
            "CREATE INDEX IF NOT EXISTS ix_support_tkt_rel_mod ON platform_support_tickets (related_module)"
        )
    )
    op.execute(
        text(
            "CREATE INDEX IF NOT EXISTS ix_support_tkt_rel_inc ON platform_support_tickets (related_incident_id)"
        )
    )
    op.execute(
        text(
            "CREATE INDEX IF NOT EXISTS ix_support_tkt_sla_pol ON platform_support_tickets (sla_policy_id)"
        )
    )

    # 4. Tenant RLS tables
    for table_name, ddl, indexes in TENANT_TABLES:
        if table_name not in existing_tables:
            op.execute(text(ddl))
            for idx_sql in indexes:
                op.execute(text(idx_sql))
        _apply_rls(table_name)


def downgrade() -> None:
    for table_name, _ddl, _indexes in reversed(TENANT_TABLES):
        op.execute(text(f"DROP POLICY IF EXISTS tenant_isolation_policy ON {table_name}"))
        op.execute(text(f"DROP TABLE IF EXISTS {table_name} CASCADE"))

    for idx_name in ("ix_support_tkt_sla_pol", "ix_support_tkt_rel_inc", "ix_support_tkt_rel_mod"):
        op.execute(text(f"DROP INDEX IF EXISTS {idx_name}"))

    for col_name in (
        "satisfaction_rating",
        "reopened_count",
        "closed_at",
        "resolved_at",
        "first_responded_at",
        "sla_policy_id",
        "related_incident_id",
        "related_module",
    ):
        op.execute(text(f"ALTER TABLE platform_support_tickets DROP COLUMN IF EXISTS {col_name}"))

    for table_name, _ddl, _indexes in reversed(GLOBAL_TABLES):
        op.execute(text(f"DROP TABLE IF EXISTS {table_name} CASCADE"))

    for col_name in (
        "locked_until",
        "failed_login_attempts",
        "force_password_reset",
        "token_version",
    ):
        op.execute(text(f"ALTER TABLE users DROP COLUMN IF EXISTS {col_name}"))
