from app.models import AnswerOption, Question
from app.models import Test as TestModel


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_auth_token_success(client):
    response = client.post(
        "/api/v1/auth/token",
        json={"client_id": "telegram-bot", "client_secret": "bot-secret-key"},
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"


def test_auth_token_invalid_credentials(client):
    response = client.post(
        "/api/v1/auth/token",
        json={"client_id": "wrong", "client_secret": "wrong"},
    )
    assert response.status_code == 401


def test_list_tests_requires_jwt(client):
    response = client.get("/api/v1/tests")
    assert response.status_code == 401


def test_list_tests_with_jwt(client, auth_headers):
    response = client.get("/api/v1/tests", headers=auth_headers)
    assert response.status_code == 200
    tests = response.json()
    assert len(tests) >= 1
    assert tests[0]["title"] == "Вводный тест для аудита"


def test_create_session(client, auth_headers, db):
    test = db.query(TestModel).first()
    response = client.post(
        "/api/v1/test-sessions",
        json={"employee_telegram_id": 123456789, "test_id": test.id},
        headers=auth_headers,
    )
    assert response.status_code == 201
    data = response.json()
    assert "session_id" in data
    assert "access_token" in data
    assert "/test/" in data["test_url"]


def test_get_session_info(client, auth_headers, db):
    test = db.query(TestModel).first()
    create_resp = client.post(
        "/api/v1/test-sessions",
        json={"employee_telegram_id": 987654321, "test_id": test.id},
        headers=auth_headers,
    )
    session_id = create_resp.json()["session_id"]

    response = client.get(f"/api/v1/test-sessions/{session_id}", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "created"
    assert data["employee_telegram_id"] == 987654321


def test_full_test_flow(client, auth_headers, db):
    test = db.query(TestModel).first()
    questions = db.query(Question).filter(Question.test_id == test.id).all()

    create_resp = client.post(
        "/api/v1/test-sessions",
        json={"employee_telegram_id": 111222333, "test_id": test.id},
        headers=auth_headers,
    )
    access_token = create_resp.json()["access_token"]
    session_id = create_resp.json()["session_id"]

    # Public: get test (starts session)
    get_resp = client.get(f"/api/v1/tests/{access_token}")
    assert get_resp.status_code == 200
    test_data = get_resp.json()
    assert len(test_data["questions"]) == 5
    for q in test_data["questions"]:
        for opt in q["options"]:
            assert "is_correct" not in opt

    assert client.get(f"/api/v1/test-sessions/{session_id}", headers=auth_headers).json()["status"] == "in_progress"

    # Submit all correct answers
    answers = []
    for q in questions:
        correct = db.query(AnswerOption).filter(
            AnswerOption.question_id == q.id, AnswerOption.is_correct.is_(True)
        ).first()
        answers.append({"question_id": q.id, "selected_option_id": correct.id})

    submit_resp = client.post(
        f"/api/v1/tests/{access_token}/submit",
        json={"answers": answers},
    )
    assert submit_resp.status_code == 200
    result = submit_resp.json()
    assert result["score"] == 100.0
    assert result["passed"] is True

    # Get result via protected endpoint
    result_resp = client.get(f"/api/v1/test-sessions/{session_id}/result", headers=auth_headers)
    assert result_resp.status_code == 200
    assert result_resp.json()["score"] == 100.0
    assert result_resp.json()["passed"] is True

    # Employee history
    history_resp = client.get("/api/v1/employees/111222333/history", headers=auth_headers)
    assert history_resp.status_code == 200
    history = history_resp.json()
    assert len(history) >= 1
    assert history[0]["status"] == "finished"
    assert history[0]["passed"] is True


def test_submit_without_jwt_works(client, auth_headers, db):
    test = db.query(TestModel).first()
    create_resp = client.post(
        "/api/v1/test-sessions",
        json={"employee_telegram_id": 444555666, "test_id": test.id},
        headers=auth_headers,
    )
    access_token = create_resp.json()["access_token"]
    client.get(f"/api/v1/tests/{access_token}")

    questions = db.query(Question).filter(Question.test_id == test.id).all()
    answers = []
    for q in questions:
        wrong = db.query(AnswerOption).filter(
            AnswerOption.question_id == q.id, AnswerOption.is_correct.is_(False)
        ).first()
        answers.append({"question_id": q.id, "selected_option_id": wrong.id})

    submit_resp = client.post(
        f"/api/v1/tests/{access_token}/submit",
        json={"answers": answers},
    )
    assert submit_resp.status_code == 200
    assert submit_resp.json()["score"] == 0.0
    assert submit_resp.json()["passed"] is False


def test_delete_test_with_sessions(db):
    from app.models import Test as TestModel
    from app.services.admin_service import assign_test, delete_test

    test = db.query(TestModel).first()
    assign_test(db, telegram_id=424242, test_id=test.id)

    assert delete_test(db, test.id) is True
    assert db.query(TestModel).filter(TestModel.id == test.id).first() is None
