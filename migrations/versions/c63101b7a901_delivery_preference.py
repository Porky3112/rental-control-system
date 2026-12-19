"""Opt in to personal WhatsApp deliveries."""
from alembic import op
import sqlalchemy as sa

revision = "c63101b7a901"
down_revision = "b716ae812cd9"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("users", sa.Column("delivery_preference", sa.String(12), nullable=False, server_default="email"))


def downgrade():
    op.drop_column("users", "delivery_preference")
