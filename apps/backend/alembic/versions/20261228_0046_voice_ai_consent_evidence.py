"""Add voice AI recording consent evidence.

The consent gate stores the granted scope and evidence alongside each interaction, so
the column the model already declares is added here for databases migrated before it.

Revision ID: 20261228_0046
Revises: 20261227_0045
"""

import sqlalchemy as sa

from alembic import op

revision = "20261228_0046"
down_revision = "20261227_0045"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "voice_ai_interactions",
        sa.Column(
            "consent_evidence_json",
            sa.JSON(),
            nullable=False,
            server_default=sa.text("'{}'::json"),
        ),
    )


def downgrade() -> None:
    op.drop_column("voice_ai_interactions", "consent_evidence_json")
