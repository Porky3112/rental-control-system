"""Optional descriptive attributes of a property."""
from alembic import op
import sqlalchemy as sa

revision = "f70e610a9c25"
down_revision = "a80ce615db27"


def upgrade():
    op.add_column("properties", sa.Column("features", sa.JSON()))


def downgrade():
    op.drop_column("properties", "features")
