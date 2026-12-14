"""Persist monthly contract obligations and one-time charge dates."""

from alembic import op
import sqlalchemy as sa


revision = "a71f2d8c9b30"
down_revision = "f2a8c6d9e410"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("contracts", sa.Column("proration_mode", sa.String(length=20), nullable=False, server_default="full_month"))
    op.add_column("contract_charges", sa.Column("charge_date", sa.Date(), nullable=True))
    op.create_table(
        "monthly_obligations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("contract_id", sa.Integer(), nullable=False),
        sa.Column("period_year", sa.Integer(), nullable=False),
        sa.Column("period_month", sa.Integer(), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["contract_id"], ["contracts.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("contract_id", "period_year", "period_month", name="uq_monthly_obligation_contract_period"),
    )
    op.create_index(op.f("ix_monthly_obligations_contract_id"), "monthly_obligations", ["contract_id"], unique=False)


def downgrade():
    op.drop_index(op.f("ix_monthly_obligations_contract_id"), table_name="monthly_obligations")
    op.drop_table("monthly_obligations")
    op.drop_column("contract_charges", "charge_date")
    op.drop_column("contracts", "proration_mode")
