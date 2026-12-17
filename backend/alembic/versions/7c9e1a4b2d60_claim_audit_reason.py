"""Add reason to claim audit events."""

from alembic import op
import sqlalchemy as sa

revision = "7c9e1a4b2d60"
down_revision = "5f7c2a91d6e4"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "claim_audit_events",
        sa.Column("reason", sa.String(length=500), nullable=True),
    )


def downgrade():
    with op.batch_alter_table("claim_audit_events") as batch_op:
        batch_op.drop_column("reason")
