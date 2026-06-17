from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.core.security import get_current_client
from app.db.session import get_db
from app.models import Employee, TestSession
from app.schemas.employee import EmployeeHistoryItem

router = APIRouter(prefix="/employees", tags=["employees"])


@router.get("/{telegram_id}/history", response_model=list[EmployeeHistoryItem])
def get_employee_history(
    telegram_id: int,
    db: Session = Depends(get_db),
    _: str = Depends(get_current_client),
) -> list[EmployeeHistoryItem]:
    employee = db.query(Employee).filter(Employee.telegram_id == telegram_id).first()
    if employee is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee not found")

    sessions = (
        db.query(TestSession)
        .options(joinedload(TestSession.test), joinedload(TestSession.result))
        .filter(TestSession.employee_id == employee.id)
        .order_by(TestSession.id.desc())
        .all()
    )

    return [
        EmployeeHistoryItem(
            session_id=s.id,
            test_id=s.test.id,
            test_title=s.test.title,
            status=s.status.value,
            score=s.result.score if s.result else None,
            passed=s.result.passed if s.result else None,
            started_at=s.started_at,
            finished_at=s.finished_at,
        )
        for s in sessions
    ]
