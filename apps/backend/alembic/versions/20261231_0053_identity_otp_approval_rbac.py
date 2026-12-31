"""Identity mobile OTP, verification policies, account approvals, role audits, and consents.

Revision ID: 20261231_0053
Revises: 20261231_0052
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "20261231_0053"
down_revision: str | Sequence[str] | None = "20261231_0052"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _enable_org_rls(table_name: str, column_name: str = "organization_id") -> None:
    op.execute(sa.text(f"ALTER TABLE {table_name} ENABLE ROW LEVEL SECURITY"))
    op.execute(sa.text(f"ALTER TABLE {table_name} FORCE ROW LEVEL SECURITY"))
    op.execute(sa.text(f"DROP POLICY IF EXISTS tenant_isolation_policy ON {table_name}"))
    op.execute(
        sa.text(
            f"CREATE POLICY tenant_isolation_policy ON {table_name} "
            f"FOR ALL USING ("
            f"{column_name} = NULLIF(current_setting('app.current_organization_id', true), '')::uuid"
            f")"
        )
    )


def upgrade() -> None:
    # 1. Extend users table (expand-only, safe defaults for existing rows)
    op.add_column("users", sa.Column("phone_e164", sa.String(24), nullable=True))
    op.add_column(
        "users", sa.Column("email_verified_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "users", sa.Column("phone_verified_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "users",
        sa.Column("account_status", sa.String(40), nullable=False, server_default="REGISTERED"),
    )
    op.add_column(
        "users",
        sa.Column("requested_persona", sa.String(24), nullable=False, server_default="CUSTOMER"),
    )
    op.add_column(
        "users", sa.Column("terms_accepted_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "users", sa.Column("privacy_accepted_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column("users", sa.Column("consent_version", sa.String(32), nullable=True))

    op.create_index("ix_users_phone_e164", "users", ["phone_e164"], unique=False)
    op.create_index("ix_users_account_status", "users", ["account_status"], unique=False)
    op.execute(
        sa.text(
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_users_phone_e164_active "
            "ON users (phone_e164) "
            "WHERE is_deleted IS FALSE AND phone_e164 IS NOT NULL"
        )
    )

    # Safe backfill so existing accounts are never locked out.
    op.execute(
        sa.text(
            "UPDATE users "
            "SET email_verified_at = COALESCE(email_verified_at, created_at, NOW()), "
            "    account_status = 'ACTIVE' "
            "WHERE is_verified IS TRUE"
        )
    )
    op.execute(
        sa.text(
            "UPDATE users "
            "SET account_status = 'EMAIL_VERIFICATION_PENDING' "
            "WHERE is_verified IS FALSE AND account_status = 'REGISTERED'"
        )
    )

    # 2. mobile_otp_challenges
    op.create_table(
        "mobile_otp_challenges",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "organization_id",
            sa.Uuid(),
            sa.ForeignKey("organizations.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("phone_e164", sa.String(24), nullable=False),
        sa.Column("purpose", sa.String(32), nullable=False),
        sa.Column("otp_hash", sa.String(128), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("attempts_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("max_attempts", sa.Integer(), nullable=False, server_default="5"),
        sa.Column("resend_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_sent_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("invalidated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index("ix_mobile_otp_challenges_user_id", "mobile_otp_challenges", ["user_id"])
    op.create_index(
        "ix_mobile_otp_challenges_org_id", "mobile_otp_challenges", ["organization_id"]
    )
    op.create_index("ix_mobile_otp_challenges_phone", "mobile_otp_challenges", ["phone_e164"])
    op.create_index(
        "ix_mobile_otp_phone_purpose_created",
        "mobile_otp_challenges",
        ["phone_e164", "purpose", "created_at"],
    )
    op.create_index(
        "ix_mobile_otp_user_purpose_created",
        "mobile_otp_challenges",
        ["user_id", "purpose", "created_at"],
    )

    # 3. sms_delivery_logs
    op.create_table(
        "sms_delivery_logs",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column(
            "organization_id",
            sa.Uuid(),
            sa.ForeignKey("organizations.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("recipient_phone_masked", sa.String(32), nullable=False),
        sa.Column(
            "category", sa.String(48), nullable=False, server_default="OTP_MOBILE_VERIFICATION"
        ),
        sa.Column("template_key", sa.String(64), nullable=False, server_default="otp_mobile"),
        sa.Column("provider_key", sa.String(32), nullable=False),
        sa.Column("external_message_id", sa.String(255), nullable=False),
        sa.Column("delivery_status", sa.String(24), nullable=False),
        sa.Column("sanitized_error", sa.Text(), nullable=True),
        sa.Column("metadata_json", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_sms_delivery_org_created", "sms_delivery_logs", ["organization_id", "created_at"]
    )
    op.create_index("ix_sms_delivery_logs_user_id", "sms_delivery_logs", ["user_id"])

    # 4. verification_policy_configs
    op.create_table(
        "verification_policy_configs",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("persona", sa.String(24), nullable=False),
        sa.Column("require_email_verification", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column(
            "require_mobile_verification", sa.Boolean(), nullable=False, server_default="true"
        ),
        sa.Column(
            "require_mobile_before_trial", sa.Boolean(), nullable=False, server_default="true"
        ),
        sa.Column("require_mfa", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("require_admin_approval", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("otp_expiry_minutes", sa.Integer(), nullable=False, server_default="10"),
        sa.Column(
            "otp_resend_cooldown_seconds", sa.Integer(), nullable=False, server_default="60"
        ),
        sa.Column("otp_max_attempts", sa.Integer(), nullable=False, server_default="5"),
        sa.Column("otp_max_sends_per_window", sa.Integer(), nullable=False, server_default="6"),
        sa.Column("otp_window_minutes", sa.Integer(), nullable=False, server_default="15"),
        sa.Column(
            "updated_by",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint("persona", name="uq_verification_policy_persona"),
    )
    # Seed baseline persona policies (idempotent).
    op.execute(
        sa.text(
            """
            INSERT INTO verification_policy_configs
                (id, persona, require_email_verification, require_mobile_verification,
                 require_mobile_before_trial, require_mfa, require_admin_approval,
                 otp_expiry_minutes, otp_resend_cooldown_seconds, otp_max_attempts,
                 otp_max_sends_per_window, otp_window_minutes)
            VALUES
                ('11111111-1111-4111-8111-111111111101', 'CUSTOMER', true, true, true, false, false, 10, 60, 5, 6, 15),
                ('11111111-1111-4111-8111-111111111102', 'PARTNER',  true, true, true, false, true,  10, 60, 5, 6, 15),
                ('11111111-1111-4111-8111-111111111103', 'ADMIN',    true, true, true, true,  true,  5,  90, 3, 4, 15)
            ON CONFLICT (persona) DO NOTHING
            """
        )
    )

    # 5. account_approval_requests
    op.create_table(
        "account_approval_requests",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "organization_id",
            sa.Uuid(),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("requested_persona", sa.String(24), nullable=False),
        sa.Column("requested_role", sa.String(48), nullable=False),
        sa.Column("approved_role", sa.String(48), nullable=True),
        sa.Column("status", sa.String(24), nullable=False, server_default="PENDING"),
        sa.Column(
            "submitted_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "reviewed_by",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("review_notes", sa.Text(), nullable=True),
        sa.Column("metadata_json", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index("ix_account_approvals_user_id", "account_approval_requests", ["user_id"])
    op.create_index(
        "ix_account_approvals_org_created",
        "account_approval_requests",
        ["organization_id", "created_at"],
    )
    op.create_index(
        "ix_account_approvals_status_persona",
        "account_approval_requests",
        ["status", "requested_persona"],
    )

    # 6. role_assignment_audits
    op.create_table(
        "role_assignment_audits",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column(
            "target_user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "organization_id",
            sa.Uuid(),
            sa.ForeignKey("organizations.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("scope", sa.String(24), nullable=False),
        sa.Column("previous_role", sa.String(48), nullable=True),
        sa.Column("new_role", sa.String(48), nullable=True),
        sa.Column("previous_status", sa.String(40), nullable=True),
        sa.Column("new_status", sa.String(40), nullable=False),
        sa.Column(
            "assigned_by",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "approved_by",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column(
            "assigned_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_role_assignment_target_assigned",
        "role_assignment_audits",
        ["target_user_id", "assigned_at"],
    )
    op.create_index(
        "ix_role_assignment_org_assigned",
        "role_assignment_audits",
        ["organization_id", "assigned_at"],
    )

    # 7. user_consents
    op.create_table(
        "user_consents",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "organization_id",
            sa.Uuid(),
            sa.ForeignKey("organizations.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("consent_type", sa.String(48), nullable=False),
        sa.Column(
            "document_version", sa.String(32), nullable=False, server_default="2026-12-01"
        ),
        sa.Column("accepted", sa.Boolean(), nullable=False),
        sa.Column(
            "accepted_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("ip_address", sa.String(64), nullable=True),
        sa.Column("user_agent", sa.String(512), nullable=True),
        sa.Column("source_app", sa.String(64), nullable=True),
        sa.Column("metadata_json", sa.JSON(), nullable=False, server_default="{}"),
    )
    op.create_index("ix_user_consents_user_id", "user_consents", ["user_id"])
    op.create_index("ix_user_consents_type", "user_consents", ["consent_type"])

    # Enable RLS on tenant-scoped approval/audit tables when org context is active.
    _enable_org_rls("account_approval_requests", "organization_id")
    _enable_org_rls("role_assignment_audits", "organization_id")


def downgrade() -> None:
    op.execute(sa.text("DROP POLICY IF EXISTS tenant_isolation_policy ON role_assignment_audits"))
    op.execute(
        sa.text("DROP POLICY IF EXISTS tenant_isolation_policy ON account_approval_requests")
    )
    op.drop_table("user_consents")
    op.drop_table("role_assignment_audits")
    op.drop_table("account_approval_requests")
    op.drop_table("verification_policy_configs")
    op.drop_table("sms_delivery_logs")
    op.drop_table("mobile_otp_challenges")
    op.execute(sa.text("DROP INDEX IF EXISTS uq_users_phone_e164_active"))
    op.drop_index("ix_users_account_status", table_name="users")
    op.drop_index("ix_users_phone_e164", table_name="users")
    op.drop_column("users", "consent_version")
    op.drop_column("users", "privacy_accepted_at")
    op.drop_column("users", "terms_accepted_at")
    op.drop_column("users", "requested_persona")
    op.drop_column("users", "account_status")
    op.drop_column("users", "phone_verified_at")
    op.drop_column("users", "email_verified_at")
    op.drop_column("users", "phone_e164")
