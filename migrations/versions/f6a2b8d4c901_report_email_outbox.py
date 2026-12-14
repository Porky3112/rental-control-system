"""Add per-user report addresses and durable outbound email queue."""

from alembic import op
import sqlalchemy as sa


revision = "f6a2b8d4c901"
down_revision = "c1f3e5a7d902"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("report_email", sa.String(255), nullable=True))
    op.add_column("users", sa.Column("report_email_verified_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("users", sa.Column("report_email_verification_hash", sa.String(64), nullable=True))
    op.add_column("users", sa.Column("report_email_verification_expires_at", sa.DateTime(timezone=True), nullable=True))
    op.create_table(
        "outbound_emails",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("recipient", sa.String(255), nullable=False),
        sa.Column("subject", sa.String(255), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("attachment_path", sa.String(500), nullable=True),
        sa.Column("dedupe_key", sa.String(255), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_error", sa.String(500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("locked_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("dedupe_key", name="uq_outbound_emails_dedupe_key"),
    )
    op.create_index("ix_outbound_emails_dedupe_key", "outbound_emails", ["dedupe_key"])
    op.create_index("ix_outbound_emails_status", "outbound_emails", ["status"])


def downgrade() -> None:
    op.drop_index("ix_outbound_emails_status", table_name="outbound_emails")
    op.drop_index("ix_outbound_emails_dedupe_key", table_name="outbound_emails")
    op.drop_table("outbound_emails")
    op.drop_column("users", "report_email_verification_expires_at")
    op.drop_column("users", "report_email_verification_hash")
    op.drop_column("users", "report_email_verified_at")
    op.drop_column("users", "report_email")
