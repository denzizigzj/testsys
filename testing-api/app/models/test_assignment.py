from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class TestAssignment(Base):
    __tablename__ = "test_assignments"

    id: Mapped[int] = mapped_column(primary_key=True)
    test_id: Mapped[int] = mapped_column(ForeignKey("tests.id", ondelete="CASCADE"), nullable=False)
    department_id: Mapped[int | None] = mapped_column(
        ForeignKey("departments.id", ondelete="SET NULL"), nullable=True
    )
    role_id: Mapped[int | None] = mapped_column(
        ForeignKey("job_roles.id", ondelete="SET NULL"), nullable=True
    )
    deadline_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    created_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("admin_users.id", ondelete="SET NULL"), nullable=True
    )

    test: Mapped["Test"] = relationship()
    department: Mapped["Department | None"] = relationship()
    role: Mapped["JobRole | None"] = relationship()
    sessions: Mapped[list["TestSession"]] = relationship(back_populates="assignment")


from app.models.admin_user import AdminUser  # noqa: E402, F401
from app.models.department import Department  # noqa: E402, F401
from app.models.job_role import JobRole  # noqa: E402, F401
from app.models.question import Test  # noqa: E402, F401
from app.models.test_session import TestSession  # noqa: E402, F401
