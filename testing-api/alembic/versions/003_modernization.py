"""Modernization: RBAC, departments, assignments, file uploads, deadlines

Revision ID: 003
Revises: 002
Create Date: 2026-06-17

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "003"
down_revision: Union[str, None] = "002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _ensure_enum(name: str, values: tuple[str, ...]) -> postgresql.ENUM:
    labels = ", ".join(f"'{v}'" for v in values)
    op.execute(
        sa.text(
            f"""
            DO $$ BEGIN
                CREATE TYPE {name} AS ENUM ({labels});
            EXCEPTION
                WHEN duplicate_object THEN NULL;
            END $$;
            """
        )
    )
    return postgresql.ENUM(*values, name=name, create_type=False)


def upgrade() -> None:
    op.execute(sa.text("ALTER TYPE question_type ADD VALUE IF NOT EXISTS 'file_upload'"))

    admin_role = _ensure_enum("admin_role", ("admin", "hr", "department_head", "auditor"))

    op.create_table(
        "departments",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )

    op.create_table(
        "job_roles",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )

    op.create_table(
        "admin_users",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("username", sa.String(length=64), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", admin_role, nullable=False),
        sa.Column("department_id", sa.Integer(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("username"),
    )

    op.create_table(
        "organization_settings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("company_name", sa.String(length=255), nullable=False, server_default="AuditTest"),
        sa.Column("logo_path", sa.String(length=512), nullable=True),
        sa.Column("signature_path", sa.String(length=512), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "test_assignments",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("test_id", sa.Integer(), nullable=False),
        sa.Column("department_id", sa.Integer(), nullable=True),
        sa.Column("role_id", sa.Integer(), nullable=True),
        sa.Column("deadline_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("created_by_id", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["created_by_id"], ["admin_users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["role_id"], ["job_roles.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["test_id"], ["tests.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.add_column("employees", sa.Column("department_id", sa.Integer(), nullable=True))
    op.add_column("employees", sa.Column("role_id", sa.Integer(), nullable=True))
    op.create_foreign_key("fk_employees_department", "employees", "departments", ["department_id"], ["id"], ondelete="SET NULL")
    op.create_foreign_key("fk_employees_role", "employees", "job_roles", ["role_id"], ["id"], ondelete="SET NULL")

    op.add_column("test_sessions", sa.Column("deadline_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("test_sessions", sa.Column("assignment_id", sa.Integer(), nullable=True))
    op.add_column("test_sessions", sa.Column("reminder_3d_sent", sa.Boolean(), nullable=False, server_default="false"))
    op.add_column("test_sessions", sa.Column("reminder_1d_sent", sa.Boolean(), nullable=False, server_default="false"))
    op.add_column("test_sessions", sa.Column("reminder_overdue_sent", sa.Boolean(), nullable=False, server_default="false"))
    op.create_foreign_key(
        "fk_test_sessions_assignment", "test_sessions", "test_assignments", ["assignment_id"], ["id"], ondelete="SET NULL"
    )

    op.add_column("session_answers", sa.Column("file_path", sa.String(length=512), nullable=True))
    op.add_column("session_answers", sa.Column("file_name", sa.String(length=255), nullable=True))
    op.add_column("session_answers", sa.Column("file_mime", sa.String(length=128), nullable=True))


def downgrade() -> None:
    op.drop_column("session_answers", "file_mime")
    op.drop_column("session_answers", "file_name")
    op.drop_column("session_answers", "file_path")

    op.drop_constraint("fk_test_sessions_assignment", "test_sessions", type_="foreignkey")
    op.drop_column("test_sessions", "reminder_overdue_sent")
    op.drop_column("test_sessions", "reminder_1d_sent")
    op.drop_column("test_sessions", "reminder_3d_sent")
    op.drop_column("test_sessions", "assignment_id")
    op.drop_column("test_sessions", "deadline_at")

    op.drop_constraint("fk_employees_role", "employees", type_="foreignkey")
    op.drop_constraint("fk_employees_department", "employees", type_="foreignkey")
    op.drop_column("employees", "role_id")
    op.drop_column("employees", "department_id")

    op.drop_table("test_assignments")
    op.drop_table("organization_settings")
    op.drop_table("admin_users")
    op.drop_table("job_roles")
    op.drop_table("departments")
    op.execute(sa.text("DROP TYPE IF EXISTS admin_role"))
