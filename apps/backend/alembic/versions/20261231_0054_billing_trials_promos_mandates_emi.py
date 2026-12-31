"""Billing trial eligibility, 80% intro promo, payment mandates, billing cycles, retries & EMI.

Revision ID: 20261231_0054
Revises: 20261231_0053
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "20261231_0054"
down_revision: str | Sequence[str] | None = "20261231_0053"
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
    # 1. billing_policy_configs (global admin-managed, secret-free)
    op.create_table(
        "billing_policy_configs",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("policy_key", sa.String(48), nullable=False, server_default="default"),
        sa.Column("trial_duration_days", sa.Integer(), nullable=False, server_default="15"),
        sa.Column(
            "min_trial_subscription_months", sa.Integer(), nullable=False, server_default="1"
        ),
        sa.Column("intro_promo_enabled", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column(
            "intro_promo_code", sa.String(64), nullable=False, server_default="FIRST_MONTH_80"
        ),
        sa.Column(
            "intro_discount_percent",
            sa.Numeric(5, 2),
            nullable=False,
            server_default="80.00",
        ),
        sa.Column("intro_promo_valid_from", sa.DateTime(timezone=True), nullable=True),
        sa.Column("intro_promo_valid_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "tax_rates_by_country",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text('\'{"IN": 18.0, "US": 0.0, "GB": 20.0}\'::jsonb'),
        ),
        sa.Column(
            "renewal_reminder_days",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[7, 3, 1]'::jsonb"),
        ),
        sa.Column(
            "dunning_retry_schedule_hours",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[24, 72, 120]'::jsonb"),
        ),
        sa.Column("grace_period_days", sa.Integer(), nullable=False, server_default="7"),
        sa.Column(
            "enabled_payment_methods",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text(
                '\'["CARD", "UPI", "UPI_AUTOPAY", "EMANDATE", "NETBANKING", "EMI"]\'::jsonb'
            ),
        ),
        sa.Column("emi_enabled", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column(
            "provider_flags",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text('\'{"mock": true, "razorpay": true, "stripe": true}\'::jsonb'),
        ),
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
        sa.UniqueConstraint("policy_key", name="uq_billing_policy_key"),
    )
    op.execute(
        sa.text(
            """
            INSERT INTO billing_policy_configs
                (id, policy_key, trial_duration_days, min_trial_subscription_months,
                 intro_promo_enabled, intro_promo_code, intro_discount_percent,
                 grace_period_days, emi_enabled)
            VALUES
                ('22222222-2222-4222-8222-222222222201', 'default', 15, 1,
                 true, 'FIRST_MONTH_80', 80.00, 7, true)
            ON CONFLICT (policy_key) DO NOTHING
            """
        )
    )

    # 2. payment_mandates
    op.create_table(
        "payment_mandates",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column(
            "organization_id",
            sa.Uuid(),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "subscription_id",
            sa.Uuid(),
            sa.ForeignKey("customer_subscriptions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "billing_profile_id",
            sa.Uuid(),
            sa.ForeignKey("billing_profiles.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("payment_provider", sa.String(32), nullable=False),
        sa.Column("method_type", sa.String(32), nullable=False),
        sa.Column("provider_mandate_ref", sa.String(255), nullable=True),
        sa.Column("provider_customer_ref", sa.String(255), nullable=True),
        sa.Column("provider_token_ref", sa.String(255), nullable=True),
        sa.Column("masked_instrument", sa.String(128), nullable=True),
        sa.Column("authorized_max_amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False, server_default="INR"),
        sa.Column("frequency", sa.String(24), nullable=False, server_default="MONTHLY"),
        sa.Column(
            "start_date",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("end_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("next_debit_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("consent_accepted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consent_version", sa.String(32), nullable=False, server_default="2026-12-01"),
        sa.Column("consent_ip", sa.String(64), nullable=True),
        sa.Column("consent_text_hash", sa.String(64), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="PENDING"),
        sa.Column("activated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revocation_reason", sa.String(255), nullable=True),
        sa.Column("last_event_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("failure_reason", sa.String(255), nullable=True),
        sa.Column(
            "metadata_payload",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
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
    )
    op.create_index(
        "ix_payment_mandates_org_created", "payment_mandates", ["organization_id", "created_at"]
    )
    op.create_index(
        "ix_payment_mandates_sub_status", "payment_mandates", ["subscription_id", "status"]
    )
    op.execute(
        sa.text(
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_payment_mandates_provider_ref "
            "ON payment_mandates (payment_provider, provider_mandate_ref) "
            "WHERE provider_mandate_ref IS NOT NULL"
        )
    )

    # 3. Extend customer_subscriptions (expand-only)
    op.add_column(
        "customer_subscriptions",
        sa.Column("duration_months", sa.Integer(), nullable=False, server_default="1"),
    )
    op.add_column(
        "customer_subscriptions",
        sa.Column("trial_eligible", sa.Boolean(), nullable=False, server_default="false"),
    )
    op.add_column(
        "customer_subscriptions",
        sa.Column(
            "trial_activation_status",
            sa.String(40),
            nullable=False,
            server_default="NOT_STARTED",
        ),
    )
    op.add_column(
        "customer_subscriptions",
        sa.Column("promo_eligible", sa.Boolean(), nullable=False, server_default="false"),
    )
    op.add_column(
        "customer_subscriptions",
        sa.Column("promo_code_applied", sa.String(64), nullable=True),
    )
    op.add_column(
        "customer_subscriptions",
        sa.Column(
            "first_month_discount_percent",
            sa.Numeric(5, 2),
            nullable=False,
            server_default="0.00",
        ),
    )
    op.add_column(
        "customer_subscriptions",
        sa.Column(
            "first_month_discount_amount",
            sa.Numeric(12, 2),
            nullable=False,
            server_default="0.00",
        ),
    )
    op.add_column(
        "customer_subscriptions",
        sa.Column(
            "recurring_amount",
            sa.Numeric(12, 2),
            nullable=False,
            server_default="0.00",
        ),
    )
    op.add_column(
        "customer_subscriptions",
        sa.Column("next_billing_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "customer_subscriptions",
        sa.Column("renewal_mode", sa.String(24), nullable=False, server_default="MANUAL"),
    )
    op.add_column(
        "customer_subscriptions",
        sa.Column(
            "active_mandate_id",
            sa.Uuid(),
            sa.ForeignKey("payment_mandates.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column(
        "customer_subscriptions",
        sa.Column(
            "payment_authorization_status",
            sa.String(40),
            nullable=False,
            server_default="NONE",
        ),
    )
    op.add_column(
        "customer_subscriptions",
        sa.Column("activated_at", sa.DateTime(timezone=True), nullable=True),
    )

    # 4. Extend payment_webhook_events
    op.add_column(
        "payment_webhook_events",
        sa.Column("provider_event_created_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "payment_webhook_events",
        sa.Column("signature_verified", sa.Boolean(), nullable=False, server_default="true"),
    )
    op.add_column(
        "payment_webhook_events",
        sa.Column("http_status_code", sa.Integer(), nullable=True),
    )
    op.add_column(
        "payment_webhook_events",
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
    )

    # 5. payment_mandate_events
    op.create_table(
        "payment_mandate_events",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column(
            "mandate_id",
            sa.Uuid(),
            sa.ForeignKey("payment_mandates.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "organization_id",
            sa.Uuid(),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("event_type", sa.String(64), nullable=False),
        sa.Column("previous_status", sa.String(24), nullable=True),
        sa.Column("new_status", sa.String(24), nullable=False),
        sa.Column("provider_event_id", sa.String(255), nullable=True),
        sa.Column(
            "actor_user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "payload_sanitized",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "occurred_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_mandate_events_mandate_occurred",
        "payment_mandate_events",
        ["mandate_id", "occurred_at"],
    )
    op.create_index(
        "ix_mandate_events_org_occurred",
        "payment_mandate_events",
        ["organization_id", "occurred_at"],
    )

    # 6. promotion_redemptions
    op.create_table(
        "promotion_redemptions",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column(
            "organization_id",
            sa.Uuid(),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("promo_code", sa.String(64), nullable=False),
        sa.Column(
            "subscription_id",
            sa.Uuid(),
            sa.ForeignKey("customer_subscriptions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "invoice_id",
            sa.Uuid(),
            sa.ForeignKey("invoices.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("identity_fingerprint", sa.String(64), nullable=False),
        sa.Column("discount_percent", sa.Numeric(5, 2), nullable=False),
        sa.Column("discount_amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False, server_default="INR"),
        sa.Column(
            "redeemed_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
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
        sa.UniqueConstraint("promo_code", "organization_id", name="uq_promo_org_redemption"),
        sa.UniqueConstraint("promo_code", "identity_fingerprint", name="uq_promo_identity_fp"),
    )
    op.create_index(
        "ix_promo_redemptions_org_created",
        "promotion_redemptions",
        ["organization_id", "created_at"],
    )

    # 7. trial_eligibility_ledger
    op.create_table(
        "trial_eligibility_ledger",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column(
            "organization_id",
            sa.Uuid(),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "subscription_id",
            sa.Uuid(),
            sa.ForeignKey("customer_subscriptions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("identity_fingerprint", sa.String(64), nullable=False),
        sa.Column("fingerprint_type", sa.String(32), nullable=False),
        sa.Column("trial_started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("trial_ended_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="CONSUMED"),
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
        sa.UniqueConstraint("identity_fingerprint", "fingerprint_type", name="uq_trial_fp_type"),
    )
    op.create_index(
        "ix_trial_ledger_org_created",
        "trial_eligibility_ledger",
        ["organization_id", "created_at"],
    )

    # 8. subscription_billing_cycles
    op.create_table(
        "subscription_billing_cycles",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column(
            "organization_id",
            sa.Uuid(),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "subscription_id",
            sa.Uuid(),
            sa.ForeignKey("customer_subscriptions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("cycle_number", sa.Integer(), nullable=False),
        sa.Column("period_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("period_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("trial_window_start", sa.DateTime(timezone=True), nullable=True),
        sa.Column("trial_window_end", sa.DateTime(timezone=True), nullable=True),
        sa.Column("base_amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("discount_percent", sa.Numeric(5, 2), nullable=False, server_default="0.00"),
        sa.Column("discount_amount", sa.Numeric(12, 2), nullable=False, server_default="0.00"),
        sa.Column("tax_rate_percent", sa.Numeric(5, 2), nullable=False, server_default="0.00"),
        sa.Column("tax_amount", sa.Numeric(12, 2), nullable=False, server_default="0.00"),
        sa.Column("total_amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False, server_default="INR"),
        sa.Column("is_intro_discounted", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("payment_mode", sa.String(24), nullable=False, server_default="MANUAL"),
        sa.Column("status", sa.String(24), nullable=False, server_default="SCHEDULED"),
        sa.Column(
            "invoice_id",
            sa.Uuid(),
            sa.ForeignKey("invoices.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "mandate_id",
            sa.Uuid(),
            sa.ForeignKey("payment_mandates.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "payment_transaction_id",
            sa.Uuid(),
            sa.ForeignKey("payment_transactions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("paid_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "reminder_sent_days",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("idempotency_key", sa.String(128), nullable=True),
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
        sa.UniqueConstraint("subscription_id", "cycle_number", name="uq_sub_billing_cycle_num"),
        sa.UniqueConstraint("idempotency_key", name="uq_sub_billing_cycle_idem"),
    )
    op.create_index(
        "ix_sub_billing_cycles_org_created",
        "subscription_billing_cycles",
        ["organization_id", "created_at"],
    )

    # 9. payment_retry_attempts
    op.create_table(
        "payment_retry_attempts",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column(
            "organization_id",
            sa.Uuid(),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "subscription_id",
            sa.Uuid(),
            sa.ForeignKey("customer_subscriptions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "cycle_id",
            sa.Uuid(),
            sa.ForeignKey("subscription_billing_cycles.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("attempt_number", sa.Integer(), nullable=False),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("attempted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(24), nullable=False, server_default="SCHEDULED"),
        sa.Column("sanitized_error", sa.String(255), nullable=True),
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
        "ix_payment_retry_org_created",
        "payment_retry_attempts",
        ["organization_id", "created_at"],
    )
    op.create_index("ix_payment_retry_due", "payment_retry_attempts", ["status", "scheduled_at"])

    # 10. payment_installment_plans
    op.create_table(
        "payment_installment_plans",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column(
            "organization_id",
            sa.Uuid(),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "invoice_id",
            sa.Uuid(),
            sa.ForeignKey("invoices.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "payment_transaction_id",
            sa.Uuid(),
            sa.ForeignKey("payment_transactions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("provider", sa.String(32), nullable=False),
        sa.Column("plan_ref", sa.String(128), nullable=False),
        sa.Column("issuer_name", sa.String(128), nullable=True),
        sa.Column("tenure_months", sa.Integer(), nullable=False),
        sa.Column("monthly_installment_amount", sa.Numeric(12, 2), nullable=False),
        sa.Column(
            "interest_rate_percent", sa.Numeric(5, 2), nullable=False, server_default="0.00"
        ),
        sa.Column(
            "total_interest_amount", sa.Numeric(12, 2), nullable=False, server_default="0.00"
        ),
        sa.Column("processing_fee", sa.Numeric(12, 2), nullable=False, server_default="0.00"),
        sa.Column("tax_amount", sa.Numeric(12, 2), nullable=False, server_default="0.00"),
        sa.Column("total_payable_amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False, server_default="INR"),
        sa.Column("is_no_cost_emi", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("supports_recurring", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("status", sa.String(24), nullable=False, server_default="PENDING"),
        sa.Column(
            "provider_metadata",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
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
    )
    op.create_index(
        "ix_installment_plans_org_created",
        "payment_installment_plans",
        ["organization_id", "created_at"],
    )

    # 11. Apply strict PostgreSQL FORCE RLS on all new tenant-scoped tables
    for tbl in (
        "payment_mandates",
        "payment_mandate_events",
        "promotion_redemptions",
        "trial_eligibility_ledger",
        "subscription_billing_cycles",
        "payment_retry_attempts",
        "payment_installment_plans",
    ):
        _enable_org_rls(tbl)


def downgrade() -> None:
    for tbl in (
        "payment_installment_plans",
        "payment_retry_attempts",
        "subscription_billing_cycles",
        "trial_eligibility_ledger",
        "promotion_redemptions",
        "payment_mandate_events",
    ):
        op.execute(sa.text(f"DROP POLICY IF EXISTS tenant_isolation_policy ON {tbl}"))
        op.drop_table(tbl)

    op.drop_column("payment_webhook_events", "retry_count")
    op.drop_column("payment_webhook_events", "http_status_code")
    op.drop_column("payment_webhook_events", "signature_verified")
    op.drop_column("payment_webhook_events", "provider_event_created_at")

    for col in (
        "activated_at",
        "payment_authorization_status",
        "active_mandate_id",
        "renewal_mode",
        "next_billing_at",
        "recurring_amount",
        "first_month_discount_amount",
        "first_month_discount_percent",
        "promo_code_applied",
        "promo_eligible",
        "trial_activation_status",
        "trial_eligible",
        "duration_months",
    ):
        op.drop_column("customer_subscriptions", col)

    op.execute(sa.text("DROP POLICY IF EXISTS tenant_isolation_policy ON payment_mandates"))
    op.execute(sa.text("DROP INDEX IF EXISTS uq_payment_mandates_provider_ref"))
    op.drop_table("payment_mandates")
    op.drop_table("billing_policy_configs")
