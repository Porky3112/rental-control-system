"""Add optional identity details to owner and tenant users."""
from alembic import op
import sqlalchemy as sa

revision = "f2a8c6d9e410"
down_revision = "e7f3c9a2b615"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("users", sa.Column("identity_type", sa.String(length=20), nullable=True))
    op.add_column("users", sa.Column("identity_number", sa.String(length=40), nullable=True))
    op.create_unique_constraint(
        "uq_users_identity_type_number",
        "users",
        ["identity_type", "identity_number"],
    )


def downgrade():
    op.drop_constraint("uq_users_identity_type_number", "users", type_="unique")
    op.drop_column("users", "identity_number")
    op.drop_column("users", "identity_type")
