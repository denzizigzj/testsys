"""Additional tests for modernization features."""

from app.models import Question, QuestionType, Test as TestModel
from app.services.admin_service import create_test


def test_result_breakdown(client, auth_headers, db):
    test = create_test(
        db,
        title="Breakdown test",
        description=None,
        time_limit_minutes=10,
        questions=[
            {
                "text": "Q1",
                "type": "single_choice",
                "options": [{"text": "Yes", "is_correct": True}, {"text": "No", "is_correct": False}],
            },
            {
                "text": "Q2",
                "type": "single_choice",
                "options": [{"text": "A", "is_correct": True}, {"text": "B", "is_correct": False}],
            },
        ],
    )
    questions = db.query(Question).filter(Question.test_id == test.id).all()

    create_resp = client.post(
        "/api/v1/test-sessions",
        json={"employee_telegram_id": 555666777, "test_id": test.id},
        headers=auth_headers,
    )
    access_token = create_resp.json()["access_token"]
    client.get(f"/api/v1/tests/{access_token}")

    answers = []
    for q in questions:
        wrong = next(o for o in q.answer_options if not o.is_correct)
        answers.append({"question_id": q.id, "selected_option_id": wrong.id})
    answers[0] = {
        "question_id": questions[0].id,
        "selected_option_id": next(o for o in questions[0].answer_options if o.is_correct).id,
    }

    client.post(f"/api/v1/tests/{access_token}/submit", json={"answers": answers})

    result_resp = client.get(f"/api/v1/tests/{access_token}/result")
    assert result_resp.status_code == 200
    data = result_resp.json()
    assert data["score"] == 50.0
    assert len(data["answers"]) == 2
    wrong_items = [a for a in data["answers"] if not a["is_correct"]]
    assert len(wrong_items) == 1
    assert wrong_items[0]["correct_option_text"] is not None


def test_group_assignment(db):
    from app.models import Department, Employee, JobRole, TestSession
    from app.services.assignment_service import create_group_assignment

    dept = Department(name="TestDept")
    role = JobRole(name="TestRole")
    db.add_all([dept, role])
    db.flush()
    db.add(Employee(telegram_id=1001, fio="A", department_id=dept.id, role_id=role.id))
    db.add(Employee(telegram_id=1002, fio="B", department_id=dept.id, role_id=role.id))
    db.commit()

    test = db.query(TestModel).first()
    assignment, count = create_group_assignment(db, test_id=test.id, department_id=dept.id)
    assert count == 2
    assert assignment.id is not None
    sessions = db.query(TestSession).filter(TestSession.assignment_id == assignment.id).all()
    assert len(sessions) == 2


def test_admin_rbac_permissions():
    from app.models import AdminRole
    from app.services.rbac import has_permission

    assert has_permission(AdminRole.AUDITOR, "review")
    assert not has_permission(AdminRole.AUDITOR, "tests.create")
    assert has_permission(AdminRole.HR, "assign.group")
    assert has_permission(AdminRole.DEPARTMENT_HEAD, "export")


def test_certificate_pdf_cyrillic(db):
    from datetime import datetime, timezone

    from app.models import Result, SessionStatus
    from app.services.admin_service import assign_test
    from app.services.certificate_service import generate_certificate_pdf
    from app.services.pdf_fonts import ensure_pdf_fonts

    ensure_pdf_fonts()
    test = db.query(TestModel).first()
    session = assign_test(db, telegram_id=9001, test_id=test.id, fio="Иванов Иван Петрович")
    session.status = SessionStatus.FINISHED
    session.finished_at = datetime.now(timezone.utc)
    db.add(Result(session_id=session.id, score=85.0, passed=True))
    db.commit()

    pdf = generate_certificate_pdf(db, session)
    assert pdf[:4] == b"%PDF"
    assert len(pdf) > 1000
