from sqlalchemy import BigInteger, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Employee(Base):
    __tablename__ = "employees"

    id: Mapped[int] = mapped_column(primary_key=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True, nullable=False, index=True)
    fio: Mapped[str] = mapped_column(String(255), nullable=False)
    department: Mapped[str | None] = mapped_column(String(255), nullable=True)
    department_id: Mapped[int | None] = mapped_column(
        ForeignKey("departments.id", ondelete="SET NULL"), nullable=True
    )
    role_id: Mapped[int | None] = mapped_column(
        ForeignKey("job_roles.id", ondelete="SET NULL"), nullable=True
    )

    department_ref: Mapped["Department | None"] = relationship(back_populates="employees")
    job_role: Mapped["JobRole | None"] = relationship(back_populates="employees")
    test_sessions: Mapped[list["TestSession"]] = relationship(back_populates="employee")


from app.models.department import Department  # noqa: E402, F401
from app.models.job_role import JobRole  # noqa: E402, F401
from app.models.test_session import TestSession  # noqa: E402, F401
