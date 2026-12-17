"""claim management controls: audit, lifecycle, archive, organization FK, decimal amount

Revision ID: 5f7c2a91d6e4
Revises: 34ab2bb13b92
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "5f7c2a91d6e4"
down_revision = "34ab2bb13b92"
branch_labels = None
depends_on = None

VALID_STATUSES = (
    "new", "pending", "under_review", "review_required",
    "in_progress", "draft", "submitted", "resolved", "closed",
)

def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    claim_columns = {c["name"] for c in inspector.get_columns("claims")}

    if "archived_at" not in claim_columns:
        with op.batch_alter_table("claims") as batch:
            batch.add_column(sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True))

    # Existing organizations were backfilled by revision 34ab2bb13b92.
    # SQLite batch mode rebuilds claims safely while retaining rows and indexes.
    inspector = inspect(bind)
    fks = inspector.get_foreign_keys("claims")
    if not any(fk.get("constrained_columns") == ["organization_id"] for fk in fks):
        with op.batch_alter_table("claims", recreate="always") as batch:
            batch.create_foreign_key(
                "fk_claims_organization_id_organizations",
                "organizations",
                ["organization_id"],
                ["id"],
                ondelete="RESTRICT",
            )

    # Preserve the current global unique claim_number index. It is relied upon
    # by existing workflow endpoints and will not be weakened in this migration.
    with op.batch_alter_table("claims", recreate="always") as batch:
        batch.alter_column(
            "billed_amount",
            existing_type=sa.Float(),
            type_=sa.Numeric(12, 2, asdecimal=True),
            existing_nullable=False,
        )

    op.create_table(
        "claim_status_history",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("claim_id", sa.Integer(), sa.ForeignKey("claims.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("old_status", sa.String(50), nullable=True),
        sa.Column("new_status", sa.String(50), nullable=False),
        sa.Column("reason", sa.String(500), nullable=True),
        sa.Column("actor_id", sa.String(100), nullable=True),
        sa.Column("actor_type", sa.String(30), nullable=False, server_default="system"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.current_timestamp()),
    )
    op.create_index("ix_claim_status_history_claim_created", "claim_status_history", ["claim_id", "created_at"])

    op.create_table(
        "claim_audit_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("claim_id", sa.Integer(), sa.ForeignKey("claims.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("event_type", sa.String(40), nullable=False),
        sa.Column("changed_fields", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("actor_id", sa.String(100), nullable=True),
        sa.Column("actor_type", sa.String(30), nullable=False, server_default="system"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.current_timestamp()),
    )
    op.create_index("ix_claim_audit_events_claim_created", "claim_audit_events", ["claim_id", "created_at"])

    # Seed a starting status event for every existing claim. No patient or claim
    # field values are copied into the audit log.
    op.execute(sa.text("""
        INSERT INTO claim_status_history
            (claim_id, old_status, new_status, reason, actor_type, created_at)
        SELECT id, NULL, lower(status), 'Initial status captured during migration',
               'system', CURRENT_TIMESTAMP
        FROM claims
    """))

def downgrade() -> None:
    op.drop_index("ix_claim_audit_events_claim_created", table_name="claim_audit_events")
    op.drop_table("claim_audit_events")
    op.drop_index("ix_claim_status_history_claim_created", table_name="claim_status_history")
    op.drop_table("claim_status_history")
    with op.batch_alter_table("claims", recreate="always") as batch:
        batch.alter_column(
            "billed_amount",
            existing_type=sa.Numeric(12, 2, asdecimal=True),
            type_=sa.Float(),
            existing_nullable=False,
        )
        batch.drop_constraint("fk_claims_organization_id_organizations", type_="foreignkey")
        batch.drop_column("archived_at")
