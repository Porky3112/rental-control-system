"""Keep WhatsApp separate from the contract phone."""
from alembic import op
import sqlalchemy as sa

revision = "b716ae812cd9"
down_revision = "d73be621ac09"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("users", sa.Column("whatsapp", sa.String(16), nullable=True))


def downgrade():
    op.drop_column("users", "whatsapp")
