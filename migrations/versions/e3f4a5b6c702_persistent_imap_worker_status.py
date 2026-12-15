"""Persist IMAP worker operational status across restarts."""

from alembic import op
import sqlalchemy as sa


revision = "e3f4a5b6c702"
down_revision = "f6a2b8d4c901"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "imap_worker_status",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("last_run_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_success_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.String(length=120), nullable=True),
        sa.Column("processed_last_run", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("imap_worker_status")
