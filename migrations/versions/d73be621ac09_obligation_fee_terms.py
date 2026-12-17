"""Freeze fee terms before enabling grace periods for new obligations."""
import sqlalchemy as sa
from alembic import op

revision = "d73be621ac09"
down_revision = "f70e610a9c25"


def upgrade():
    op.add_column("alert_rules", sa.Column("on_fee_start", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("contracts", sa.Column("apply_grace", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("monthly_obligations", sa.Column("fee_rate", sa.Numeric(8, 5)))
    op.add_column("monthly_obligations", sa.Column("fee_grace_days", sa.Integer(), nullable=False, server_default="0"))
    op.execute("""
        UPDATE monthly_obligations o SET fee_rate =
            CASE WHEN c.late_fee_enabled THEN COALESCE(c.late_fee_daily_rate, 0) ELSE 0 END
        FROM contracts c WHERE c.id = o.contract_id
    """)


def downgrade():
    op.drop_column("alert_rules", "on_fee_start")
    op.drop_column("monthly_obligations", "fee_grace_days")
    op.drop_column("monthly_obligations", "fee_rate")
    op.drop_column("contracts", "apply_grace")
