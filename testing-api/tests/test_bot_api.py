"""Tests for Telegram bot API endpoints."""

from app.models import AdminRole, AdminUser, Department, Employee
from app.services.admin_service import assign_test
from app.services.rbac import hash_password


def test_bot_profile_and_state(client, auth_headers):
    resp = client.get("/api/v1/bot/profile/777001", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["role"] == "employee"
    assert data["role_label"] == "Сотрудник"

    state_resp = client.put(
        "/api/v1/bot/state/777001",
        headers=auth_headers,
        json={"section": "tests"},
    )
    assert state_resp.status_code == 200
    assert state_resp.json()["section"] == "tests"

    get_state = client.get("/api/v1/bot/state/777001", headers=auth_headers)
    assert get_state.json()["section"] == "tests"


def test_bot_assigned_tests_with_deadline(client, auth_headers, db):
    from app.models import Test as TestModel

    test = db.query(TestModel).first()
    session = assign_test(
        db,
        telegram_id=888001,
        test_id=test.id,
        fio="Тестов Тест Тестович",
    )
    resp = client.get("/api/v1/bot/assignments/888001", headers=auth_headers)
    assert resp.status_code == 200
    items = resp.json()
    assert len(items) >= 1
    assert items[0]["session_id"] == session.id
    assert "test_url" in items[0]


def test_bot_manager_employees_and_export(client, auth_headers, db):
    dept = Department(name="BotDept")
    db.add(dept)
    db.flush()
    db.add(Employee(telegram_id=7001, fio="Emp One", department_id=dept.id))
    db.add(
        AdminUser(
            username="hr_bot",
            password_hash=hash_password("secret"),
            role=AdminRole.HR,
            telegram_id=900001,
        )
    )
    db.commit()

    emp_resp = client.get("/api/v1/bot/employees/900001", headers=auth_headers)
    assert emp_resp.status_code == 200
    assert len(emp_resp.json()) >= 1

    export_resp = client.get("/api/v1/bot/export/900001", headers=auth_headers)
    assert export_resp.status_code == 200
    assert len(export_resp.content) > 100


def test_bot_protocol_pdf(client, auth_headers, db):
    from datetime import datetime, timezone

    from app.models import Result, SessionStatus, Test as TestModel

    test = db.query(TestModel).first()
    session = assign_test(db, telegram_id=888002, test_id=test.id, fio="PDF User")
    session.status = SessionStatus.FINISHED
    session.finished_at = datetime.now(timezone.utc)
    db.add(Result(session_id=session.id, score=90.0, passed=True))
    db.commit()

    cert = client.get(
        f"/api/v1/bot/sessions/888002/{session.id}/certificate",
        headers=auth_headers,
    )
    assert cert.status_code == 200
    assert cert.content[:4] == b"%PDF"

    proto = client.get(
        f"/api/v1/bot/sessions/888002/{session.id}/protocol",
        headers=auth_headers,
    )
    assert proto.status_code == 200
    assert proto.content[:4] == b"%PDF"
