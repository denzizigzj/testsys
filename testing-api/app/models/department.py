from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Department(Base):
    __tablename__ = "departments"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)

    employees: Mapped[list["Employee"]] = relationship(back_populates="department_ref")
    admin_users: Mapped[list["AdminUser"]] = relationship(back_populates="department")


from app.models.admin_user import AdminUser  # noqa: E402, F401
from app.models.employee import Employee  # noqa: E402, F401
