"""Add termination metadata to rental contracts."""
from alembic import op
import sqlalchemy as sa

revision = "d6e9b1a4c207"
down_revision = "c4a8e5d7f210"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "contracts",
        sa.Column("terminated_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "contracts",
        sa.Column("termination_reason", sa.Text(), nullable=True),
    )


def downgrade():
    op.drop_column("contracts", "termination_reason")
    op.drop_column("contracts", "terminated_at")
