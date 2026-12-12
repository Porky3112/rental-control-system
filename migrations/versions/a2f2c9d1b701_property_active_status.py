"""Add active status to properties."""
from alembic import op
import sqlalchemy as sa

revision = "a2f2c9d1b701"
down_revision = "e9591d89e472"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "properties",
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
    )


def downgrade():
    op.drop_column("properties", "is_active")
