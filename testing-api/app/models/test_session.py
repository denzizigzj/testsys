import enum
import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class SessionStatus(str, enum.Enum):
    CREATED = "created"
    IN_PROGRESS = "in_progress"
    PENDING_REVIEW = "pending_review"
    FINISHED = "finished"


class TestSession(Base):
    __tablename__ = "test_sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.id", ondelete="CASCADE"), nullable=False
    )
    test_id: Mapped[int] = mapped_column(
        ForeignKey("tests.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[SessionStatus] = mapped_column(
        Enum(SessionStatus, name="session_status", values_callable=lambda x: [e.value for e in x]),
        nullable=False,
        default=SessionStatus.CREATED,
    )
    access_token: Mapped[str] = mapped_column(
        String(36), unique=True, nullable=False, default=lambda: str(uuid.uuid4())
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    deadline_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    assignment_id: Mapped[int | None] = mapped_column(
        ForeignKey("test_assignments.id", ondelete="SET NULL"), nullable=True
    )
    reminder_3d_sent: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    reminder_1d_sent: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    reminder_overdue_sent: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    employee: Mapped["Employee"] = relationship(back_populates="test_sessions")
    test: Mapped["Test"] = relationship(back_populates="test_sessions")
    assignment: Mapped["TestAssignment | None"] = relationship(back_populates="sessions")
    session_answers: Mapped[list["SessionAnswer"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )
    result: Mapped["Result | None"] = relationship(
        back_populates="session", uselist=False, cascade="all, delete-orphan"
    )


from app.models.employee import Employee  # noqa: E402, F401
from app.models.result import Result  # noqa: E402, F401
from app.models.session_answer import SessionAnswer  # noqa: E402, F401
from app.models.question import Test  # noqa: E402, F401
from app.models.test_assignment import TestAssignment  # noqa: E402, F401
