"""Enforce one active contract per property."""
from alembic import op
import sqlalchemy as sa

revision = "c4a8e5d7f210"
down_revision = "a2f2c9d1b701"
branch_labels = None
depends_on = None

INDEX_NAME = "uq_contracts_one_active_per_property"


def upgrade():
    bind = op.get_bind()
    duplicates = bind.execute(
        sa.text(
            """
            SELECT property_id, COUNT(*) AS active_count
            FROM contracts
            WHERE active IS TRUE
            GROUP BY property_id
            HAVING COUNT(*) > 1
            ORDER BY property_id
            """
        )
    ).fetchall()
    if duplicates:
        summary = ", ".join(
            f"propiedad {row.property_id}: {row.active_count} contratos activos"
            for row in duplicates
        )
        raise RuntimeError(
            "No se puede aplicar la regla de contrato único: se encontraron "
            f"duplicados históricos ({summary}). No se modificó ningún contrato; "
            "revise y cierre manualmente los contratos que correspondan."
        )

    op.create_index(
        INDEX_NAME,
        "contracts",
        ["property_id"],
        unique=True,
        postgresql_where=sa.text("active IS TRUE"),
    )


def downgrade():
    op.drop_index(INDEX_NAME, table_name="contracts")
