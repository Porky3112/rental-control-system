"""Add transfer destinations and embedded QR images to payment channels."""

import sqlalchemy as sa
from alembic import op

revision = "a80ce615db27"
down_revision = "b6e12a45fc90"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("payment_channels", sa.Column("destination", sa.String(160)))
    op.add_column("payment_channels", sa.Column("qr_image", sa.Text()))


def downgrade():
    op.drop_column("payment_channels", "qr_image")
    op.drop_column("payment_channels", "destination")
