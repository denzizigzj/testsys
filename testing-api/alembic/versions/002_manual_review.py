"""Manual review and text questions

Revision ID: 002
Revises: 001
Create Date: 2026-06-14

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "002"
down_revision: Union[str, None] = "001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(sa.text("ALTER TYPE question_type ADD VALUE IF NOT EXISTS 'text_input'"))
    op.execute(sa.text("ALTER TYPE session_status ADD VALUE IF NOT EXISTS 'pending_review'"))

    op.add_column("questions", sa.Column("reference_answer", sa.Text(), nullable=True))

    op.alter_column("session_answers", "selected_option_id", existing_type=sa.Integer(), nullable=True)
    op.add_column("session_answers", sa.Column("text_answer", sa.Text(), nullable=True))
    op.add_column("session_answers", sa.Column("is_correct", sa.Boolean(), nullable=True))


def downgrade() -> None:
    op.drop_column("session_answers", "is_correct")
    op.drop_column("session_answers", "text_answer")
    op.alter_column("session_answers", "selected_option_id", existing_type=sa.Integer(), nullable=False)
    op.drop_column("questions", "reference_answer")
