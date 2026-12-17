"""Add appeal follow-up, payer response and status history."""

from alembic import op
import sqlalchemy as sa

revision = "20261217_appeal_tracking"
down_revision = "7c9e1a4b2d60"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("appeals", sa.Column("follow_up_date", sa.Date(), nullable=True))
    op.add_column("appeals", sa.Column("follow_up_by", sa.String(150), nullable=True))
    op.add_column("appeals", sa.Column("follow_up_note", sa.Text(), nullable=True))
    op.add_column("appeals", sa.Column("payer_response", sa.Text(), nullable=True))
    op.add_column("appeals", sa.Column("payer_response_by", sa.String(150), nullable=True))
    op.add_column("appeals", sa.Column("payer_response_date", sa.DateTime(timezone=True), nullable=True))

    op.create_table(
        "appeal_status_history",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("appeal_id", sa.Integer(), sa.ForeignKey("appeals.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("event_type", sa.String(50), nullable=False, server_default="status_changed"),
        sa.Column("old_status", sa.String(50), nullable=True),
        sa.Column("new_status", sa.String(50), nullable=True),
        sa.Column("actor", sa.String(150), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_appeal_status_history_appeal_id",
        "appeal_status_history", ["appeal_id"]
    )


def downgrade():
    op.drop_index("ix_appeal_status_history_appeal_id", table_name="appeal_status_history")
    op.drop_table("appeal_status_history")
    op.drop_column("appeals", "payer_response_date")
    op.drop_column("appeals", "payer_response_by")
    op.drop_column("appeals", "payer_response")
    op.drop_column("appeals", "follow_up_note")
    op.drop_column("appeals", "follow_up_by")
    op.drop_column("appeals", "follow_up_date")
