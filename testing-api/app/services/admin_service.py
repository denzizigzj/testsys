import uuid
from datetime import datetime, timezone

from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.models import (
    AnswerOption,
    Department,
    Employee,
    JobRole,
    Question,
    QuestionType,
    Result,
    SessionAnswer,
    SessionStatus,
    Test,
    TestSession,
)


def get_dashboard_stats(db: Session) -> dict:
    total_tests = db.query(func.count(Test.id)).scalar() or 0
    total_employees = db.query(func.count(Employee.id)).scalar() or 0
    total_sessions = db.query(func.count(TestSession.id)).scalar() or 0
    finished = db.query(func.count(TestSession.id)).filter(
        TestSession.status == SessionStatus.FINISHED
    ).scalar() or 0
    pending = db.query(func.count(TestSession.id)).filter(
        TestSession.status == SessionStatus.PENDING_REVIEW
    ).scalar() or 0
    passed = db.query(func.count(Result.id)).filter(Result.passed.is_(True)).scalar() or 0
    pass_rate = round((passed / finished) * 100, 1) if finished else 0.0
    return {
        "total_tests": total_tests,
        "total_employees": total_employees,
        "total_sessions": total_sessions,
        "finished_sessions": finished,
        "pending_review": pending,
        "pass_rate": pass_rate,
    }


def _parse_question_type(raw: str) -> QuestionType:
    try:
        return QuestionType(raw)
    except ValueError:
        return QuestionType.SINGLE_CHOICE


def create_test(
    db: Session,
    *,
    title: str,
    description: str | None,
    time_limit_minutes: int,
    questions: list[dict],
) -> Test:
    test = Test(title=title, description=description, time_limit_minutes=time_limit_minutes)
    db.add(test)
    db.flush()

    for q_data in questions:
        q_type = _parse_question_type(q_data.get("type", "single_choice"))
        question = Question(
            test_id=test.id,
            text=q_data["text"],
            type=q_type,
            reference_answer=(q_data.get("reference_answer") or "").strip() or None,
        )
        db.add(question)
        db.flush()

        if q_type in (QuestionType.TEXT_INPUT, QuestionType.FILE_UPLOAD):
            continue

        for opt in q_data.get("options", []):
            db.add(
                AnswerOption(
                    question_id=question.id,
                    text=opt["text"],
                    is_correct=opt["is_correct"],
                )
            )

    db.commit()
    db.refresh(test)
    return test


def delete_test(db: Session, test_id: int) -> bool:
    test = db.query(Test).filter(Test.id == test_id).first()
    if test is None:
        return False
    db.delete(test)
    db.commit()
    return True


def assign_test(
    db: Session,
    *,
    telegram_id: int,
    test_id: int,
    fio: str | None = None,
    department: str | None = None,
    department_id: int | None = None,
    deadline_at: datetime | None = None,
) -> TestSession:
    test = db.query(Test).filter(Test.id == test_id).first()
    if test is None:
        raise ValueError("Тест не найден")

    employee = db.query(Employee).filter(Employee.telegram_id == telegram_id).first()
    if employee is None:
        employee = Employee(
            telegram_id=telegram_id,
            fio=fio or f"Сотрудник {telegram_id}",
            department=department,
        )
        db.add(employee)
        db.flush()
    else:
        if fio:
            employee.fio = fio
        if department:
            employee.department = department
        if department_id:
            employee.department_id = department_id
            dept = db.query(Department).filter(Department.id == department_id).first()
            if dept:
                employee.department = dept.name

    access_token = str(uuid.uuid4())
    session = TestSession(
        employee_id=employee.id,
        test_id=test.id,
        status=SessionStatus.CREATED,
        access_token=access_token,
        deadline_at=deadline_at,
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


def create_preview_session(db: Session, test_id: int) -> TestSession:
    return assign_test(
        db,
        telegram_id=0,
        test_id=test_id,
        fio="Предпросмотр (админ)",
        department="Демо",
    )


def list_sessions(
    db: Session,
    limit: int = 50,
    status: SessionStatus | None = None,
    department_id: int | None = None,
) -> list[TestSession]:
    q = (
        db.query(TestSession)
        .options(
            joinedload(TestSession.employee).joinedload(Employee.department_ref),
            joinedload(TestSession.test),
            joinedload(TestSession.result),
        )
        .order_by(TestSession.id.desc())
    )
    if status is not None:
        q = q.filter(TestSession.status == status)
    if department_id is not None:
        q = q.filter(TestSession.employee.has(department_id=department_id))
    return q.limit(limit).all()


def list_test_sessions(db: Session, test_id: int, limit: int = 20) -> list[TestSession]:
    return (
        db.query(TestSession)
        .options(joinedload(TestSession.employee), joinedload(TestSession.result))
        .filter(TestSession.test_id == test_id)
        .order_by(TestSession.id.desc())
        .limit(limit)
        .all()
    )


def list_employees(db: Session, department_id: int | None = None) -> list[Employee]:
    q = (
        db.query(Employee)
        .options(joinedload(Employee.department_ref), joinedload(Employee.job_role))
        .order_by(Employee.id.desc())
    )
    if department_id is not None:
        q = q.filter(Employee.department_id == department_id)
    return q.all()


def list_departments(db: Session) -> list[Department]:
    return db.query(Department).order_by(Department.name).all()


def list_job_roles(db: Session) -> list[JobRole]:
    return db.query(JobRole).order_by(JobRole.name).all()


def get_test_detail(db: Session, test_id: int) -> Test | None:
    return (
        db.query(Test)
        .options(joinedload(Test.questions).joinedload(Question.answer_options))
        .filter(Test.id == test_id)
        .first()
    )


def get_test_mode(test: Test) -> str:
    types = {q.type for q in test.questions}
    manual_types = {QuestionType.TEXT_INPUT, QuestionType.FILE_UPLOAD}
    has_manual = bool(types & manual_types)
    has_choice = QuestionType.SINGLE_CHOICE in types or QuestionType.MULTI_CHOICE in types
    if has_manual and has_choice:
        return "mixed"
    if has_manual:
        return "manual"
    return "auto"


def get_session_for_review(db: Session, session_id: int) -> TestSession | None:
    return (
        db.query(TestSession)
        .options(
            joinedload(TestSession.employee),
            joinedload(TestSession.test).joinedload(Test.questions),
            joinedload(TestSession.session_answers).joinedload(SessionAnswer.question),
            joinedload(TestSession.result),
        )
        .filter(TestSession.id == session_id)
        .first()
    )


def finalize_session_score(db: Session, session: TestSession) -> Result:
    questions = {q.id: q for q in session.test.questions}
    answers = session.session_answers
    total = len(questions)
    correct = sum(1 for a in answers if a.is_correct is True)
    score = round((correct / total) * 100, 2) if total else 0.0
    passed = score >= settings.PASS_THRESHOLD

    if session.result:
        session.result.score = score
        session.result.passed = passed
        result = session.result
    else:
        result = Result(session_id=session.id, score=score, passed=passed)
        db.add(result)

    session.status = SessionStatus.FINISHED
    session.finished_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(result)
    return result


def submit_manual_review(
    db: Session,
    session_id: int,
    grades: dict[int, bool],
) -> Result:
    session = get_session_for_review(db, session_id)
    if session is None:
        raise ValueError("Сессия не найдена")
    if session.status != SessionStatus.PENDING_REVIEW:
        raise ValueError("Сессия не ожидает проверки")

    answer_map = {a.id: a for a in session.session_answers}
    for answer_id, is_correct in grades.items():
        if answer_id not in answer_map:
            raise ValueError(f"Ответ #{answer_id} не найден")
        answer = answer_map[answer_id]
        if answer.question.type not in (QuestionType.TEXT_INPUT, QuestionType.FILE_UPLOAD):
            raise ValueError("Проверять можно только свободные ответы и файлы")
        answer.is_correct = is_correct

    pending = [a for a in session.session_answers if a.is_correct is None]
    if pending:
        raise ValueError("Проверьте все свободные ответы")

    return finalize_session_score(db, session)
