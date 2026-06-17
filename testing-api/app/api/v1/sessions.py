import uuid



from fastapi import APIRouter, Depends, HTTPException, status

from sqlalchemy.orm import Session, joinedload



from app.core.config import settings

from app.core.security import get_current_client

from app.db.session import get_db

from app.models import Employee, SessionStatus, Test, TestSession

from app.schemas.session import (

    AnswerReviewItem,

    SessionResultResponse,

    TestSessionCreate,

    TestSessionCreateResponse,

    TestSessionInfo,

)

from app.services.result_service import build_session_result



router = APIRouter(prefix="/test-sessions", tags=["test-sessions"])





def _get_session_or_404(db: Session, session_id: int) -> TestSession:

    session = (

        db.query(TestSession)

        .options(joinedload(TestSession.employee), joinedload(TestSession.test))

        .filter(TestSession.id == session_id)

        .first()

    )

    if session is None:

        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test session not found")

    return session





@router.post("", response_model=TestSessionCreateResponse, status_code=status.HTTP_201_CREATED)

def create_test_session(

    body: TestSessionCreate,

    db: Session = Depends(get_db),

    _: str = Depends(get_current_client),

) -> TestSessionCreateResponse:

    test = db.query(Test).filter(Test.id == body.test_id).first()

    if test is None:

        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test not found")



    employee = db.query(Employee).filter(Employee.telegram_id == body.employee_telegram_id).first()

    if employee is None:

        employee = Employee(

            telegram_id=body.employee_telegram_id,

            fio=f"Employee {body.employee_telegram_id}",

        )

        db.add(employee)

        db.flush()



    access_token = str(uuid.uuid4())

    session = TestSession(

        employee_id=employee.id,

        test_id=test.id,

        status=SessionStatus.CREATED,

        access_token=access_token,

    )

    db.add(session)

    db.commit()

    db.refresh(session)



    test_url = f"{settings.BASE_URL}/test/{access_token}"

    return TestSessionCreateResponse(

        session_id=session.id,

        access_token=access_token,

        test_url=test_url,

    )





@router.get("/{session_id}", response_model=TestSessionInfo)

def get_test_session(

    session_id: int,

    db: Session = Depends(get_db),

    _: str = Depends(get_current_client),

) -> TestSessionInfo:

    session = _get_session_or_404(db, session_id)

    return TestSessionInfo(

        session_id=session.id,

        status=session.status.value,

        employee_telegram_id=session.employee.telegram_id,

        employee_fio=session.employee.fio,

        test_id=session.test.id,

        test_title=session.test.title,

        started_at=session.started_at,

        finished_at=session.finished_at,

        deadline_at=session.deadline_at,

        test_url=f"{settings.BASE_URL}/test/{session.access_token}",

    )





@router.get("/{session_id}/result", response_model=SessionResultResponse)

def get_session_result(

    session_id: int,

    db: Session = Depends(get_db),

    _: str = Depends(get_current_client),

) -> SessionResultResponse:

    session = _get_session_or_404(db, session_id)

    try:

        data = build_session_result(db, session)

    except ValueError as exc:

        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc



    return SessionResultResponse(

        score=data["score"],

        passed=data["passed"],

        finished_at=data["finished_at"],

        certificate_url=data["certificate_url"] if data["passed"] else None,

        answers=[AnswerReviewItem(**a) for a in data["answers"]],

    )

