import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models import Employee, SessionStatus, Test, TestAssignment, TestSession


def create_group_assignment(
    db: Session,
    *,
    test_id: int,
    department_id: int | None = None,
    role_id: int | None = None,
    deadline_at: datetime | None = None,
    created_by_id: int | None = None,
) -> tuple[TestAssignment, int]:
    test = db.query(Test).filter(Test.id == test_id).first()
    if test is None:
        raise ValueError("Тест не найден")
    if department_id is None and role_id is None:
        raise ValueError("Укажите отдел и/или роль")

    q = db.query(Employee)
    if department_id is not None:
        q = q.filter(Employee.department_id == department_id)
    if role_id is not None:
        q = q.filter(Employee.role_id == role_id)
    employees = q.all()
    if not employees:
        raise ValueError("Нет сотрудников по выбранным критериям")

    assignment = TestAssignment(
        test_id=test.id,
        department_id=department_id,
        role_id=role_id,
        deadline_at=deadline_at,
        created_by_id=created_by_id,
    )
    db.add(assignment)
    db.flush()

    count = 0
    for employee in employees:
        db.add(
            TestSession(
                employee_id=employee.id,
                test_id=test.id,
                status=SessionStatus.CREATED,
                access_token=str(uuid.uuid4()),
                deadline_at=deadline_at,
                assignment_id=assignment.id,
            )
        )
        count += 1

    db.commit()
    db.refresh(assignment)
    return assignment, count


def is_deadline_passed(session: TestSession) -> bool:
    if session.deadline_at is None:
        return False
    deadline = session.deadline_at
    if deadline.tzinfo is None:
        deadline = deadline.replace(tzinfo=timezone.utc)
    return datetime.now(timezone.utc) > deadline
