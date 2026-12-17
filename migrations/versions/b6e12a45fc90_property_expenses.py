"""Record paid property expenses and optional PDF evidence."""

import sqlalchemy as sa
from alembic import op

revision = "b6e12a45fc90"
down_revision = "e3f4a5b6c702"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "property_expenses",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("property_id", sa.Integer(), sa.ForeignKey("properties.id"), nullable=False),
        sa.Column("concept", sa.String(160), nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("paid_on", sa.Date(), nullable=False),
        sa.Column("receipt", sa.LargeBinary()),
        sa.Column("void_reason", sa.String(300)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("amount > 0", name="ck_expense_positive"),
    )
    op.create_index("ix_property_expenses_property_id", "property_expenses", ["property_id"])


def downgrade():
    op.drop_table("property_expenses")
