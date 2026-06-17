"""Bot features: user state FSM and admin telegram linking

Revision ID: 004
Revises: 003
Create Date: 2026-06-17

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "004"
down_revision: Union[str, None] = "003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("admin_users", sa.Column("telegram_id", sa.BigInteger(), nullable=True))
    op.create_index(op.f("ix_admin_users_telegram_id"), "admin_users", ["telegram_id"], unique=True)

    op.create_table(
        "bot_user_states",
        sa.Column("telegram_id", sa.BigInteger(), nullable=False),
        sa.Column("section", sa.String(length=64), nullable=False, server_default="main"),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("telegram_id"),
    )


def downgrade() -> None:
    op.drop_table("bot_user_states")
    op.drop_index(op.f("ix_admin_users_telegram_id"), table_name="admin_users")
    op.drop_column("admin_users", "telegram_id")
