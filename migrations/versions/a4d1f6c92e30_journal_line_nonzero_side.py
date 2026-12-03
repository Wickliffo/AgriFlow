"""Require every journal line to contain a non-zero debit or credit.

Revision ID: a4d1f6c92e30
Revises: 166675bccc16
"""

from alembic import op

revision = "a4d1f6c92e30"
down_revision = "166675bccc16"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("journal_lines") as batch_op:
        batch_op.create_check_constraint(
            "ck_journal_lines_nonzero_side",
            "debit > 0 OR credit > 0",
        )


def downgrade() -> None:
    with op.batch_alter_table("journal_lines") as batch_op:
        batch_op.drop_constraint(
            "ck_journal_lines_nonzero_side",
            type_="check",
        )
