"""Add PDF document metadata to rental contracts."""
from alembic import op
import sqlalchemy as sa

revision = "e7f3c9a2b615"
down_revision = "d6e9b1a4c207"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "contracts",
        sa.Column("document_path", sa.String(length=500), nullable=True),
    )
    op.add_column(
        "contracts",
        sa.Column("document_generated_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade():
    op.drop_column("contracts", "document_generated_at")
    op.drop_column("contracts", "document_path")
