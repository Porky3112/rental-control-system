"""Add predeclared payment intents, obligation allocations and bank notices."""

from alembic import op
import sqlalchemy as sa


revision = "c1f3e5a7d902"
down_revision = "a71f2d8c9b30"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("contracts", sa.Column("late_fee_daily_rate", sa.Numeric(8, 5), nullable=True))
    op.add_column("contracts", sa.Column("payment_allocation_order", sa.String(length=20), nullable=True))

    op.create_table(
        "payment_intents",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("contract_id", sa.Integer(), sa.ForeignKey("contracts.id"), nullable=False),
        sa.Column("tenant_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("reference", sa.String(length=80), nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="pending"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("confirmed_by_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("payment_id", sa.Integer(), sa.ForeignKey("payments.id"), nullable=True),
        sa.UniqueConstraint("reference", name="uq_payment_intents_reference"),
        sa.UniqueConstraint("payment_id", name="uq_payment_intents_payment"),
    )
    op.create_index("ix_payment_intents_contract_id", "payment_intents", ["contract_id"])
    op.create_index("ix_payment_intents_tenant_id", "payment_intents", ["tenant_id"])
    op.create_index("ix_payment_intents_status", "payment_intents", ["status"])

    op.create_table(
        "payment_intent_allocations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("intent_id", sa.Integer(), sa.ForeignKey("payment_intents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("obligation_id", sa.Integer(), sa.ForeignKey("monthly_obligations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.UniqueConstraint("intent_id", "obligation_id", name="uq_intent_allocation_obligation"),
    )
    op.create_index("ix_payment_intent_allocations_intent_id", "payment_intent_allocations", ["intent_id"])
    op.create_index("ix_payment_intent_allocations_obligation_id", "payment_intent_allocations", ["obligation_id"])

    op.create_table(
        "payment_allocations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("payment_id", sa.Integer(), sa.ForeignKey("payments.id", ondelete="CASCADE"), nullable=False),
        sa.Column("obligation_id", sa.Integer(), sa.ForeignKey("monthly_obligations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("principal_amount", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("late_fee_amount", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.UniqueConstraint("payment_id", "obligation_id", name="uq_payment_allocation_obligation"),
    )
    op.create_index("ix_payment_allocations_payment_id", "payment_allocations", ["payment_id"])
    op.create_index("ix_payment_allocations_obligation_id", "payment_allocations", ["obligation_id"])

    op.create_table(
        "bank_payment_notices",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("fingerprint", sa.String(length=64), nullable=False),
        sa.Column("sender", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("subject", sa.String(length=500), nullable=False, server_default=""),
        sa.Column("contract_id", sa.Integer(), nullable=True),
        sa.Column("amount", sa.Numeric(14, 2), nullable=True),
        sa.Column("reference", sa.String(length=160), nullable=True),
        sa.Column("paid_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="pending"),
        sa.Column("review_reason", sa.String(length=300), nullable=False, server_default=""),
        sa.Column("intent_id", sa.Integer(), sa.ForeignKey("payment_intents.id"), nullable=True),
        sa.Column("payment_id", sa.Integer(), sa.ForeignKey("payments.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("fingerprint", name="uq_bank_payment_notices_fingerprint"),
    )
    op.create_index("ix_bank_payment_notices_fingerprint", "bank_payment_notices", ["fingerprint"])
    op.create_index("ix_bank_payment_notices_status", "bank_payment_notices", ["status"])


def downgrade() -> None:
    op.drop_index("ix_bank_payment_notices_status", table_name="bank_payment_notices")
    op.drop_index("ix_bank_payment_notices_fingerprint", table_name="bank_payment_notices")
    op.drop_table("bank_payment_notices")
    op.drop_index("ix_payment_allocations_obligation_id", table_name="payment_allocations")
    op.drop_index("ix_payment_allocations_payment_id", table_name="payment_allocations")
    op.drop_table("payment_allocations")
    op.drop_index("ix_payment_intent_allocations_obligation_id", table_name="payment_intent_allocations")
    op.drop_index("ix_payment_intent_allocations_intent_id", table_name="payment_intent_allocations")
    op.drop_table("payment_intent_allocations")
    op.drop_index("ix_payment_intents_status", table_name="payment_intents")
    op.drop_index("ix_payment_intents_tenant_id", table_name="payment_intents")
    op.drop_index("ix_payment_intents_contract_id", table_name="payment_intents")
    op.drop_table("payment_intents")
    op.drop_column("contracts", "payment_allocation_order")
    op.drop_column("contracts", "late_fee_daily_rate")
