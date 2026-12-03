"""Add deterministic per-payment ordering to payment transitions."""

import sqlalchemy as sa
from alembic import op

revision = "b7c3e9d2f410"
down_revision = "a4d1f6c92e30"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "payment_transitions",
        sa.Column("sequence_number", sa.Integer(), nullable=True),
    )

    # Existing rows have no recorded chronology. This gives them a
    # deterministic backfill order; it does not claim historical chronology.
    op.execute(
        sa.text(
            """
            WITH ranked_transitions AS (
                SELECT id,
                       ROW_NUMBER() OVER (
                           PARTITION BY payment_instruction_id
                           ORDER BY id
                       ) AS sequence_number
                FROM payment_transitions
            )
            UPDATE payment_transitions AS transitions
            SET sequence_number = ranked_transitions.sequence_number
            FROM ranked_transitions
            WHERE transitions.id = ranked_transitions.id
            """
        )
    )

    op.alter_column(
        "payment_transitions",
        "sequence_number",
        existing_type=sa.Integer(),
        nullable=False,
    )
    op.create_unique_constraint(
        "uq_payment_transitions_payment_sequence",
        "payment_transitions",
        ["payment_instruction_id", "sequence_number"],
    )


def downgrade() -> None:
    op.drop_constraint(
        "uq_payment_transitions_payment_sequence",
        "payment_transitions",
        type_="unique",
    )
    op.drop_column("payment_transitions", "sequence_number")
