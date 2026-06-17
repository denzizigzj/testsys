from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.core.security import get_current_client
from app.db.session import get_db
from app.models import (
    Question,
    QuestionType,
    Result,
    SessionAnswer,
    SessionStatus,
    Test,
    TestSession,
)
from app.schemas.test import (
    AnswerOptionPublic,
    AnswerReviewItem,
    FileUploadResponse,
    QuestionPublic,
    TestListItem,
    TestPublicResponse,
    TestResultResponse,
    TestSubmitRequest,
    TestSubmitResponse,
)
from app.services.assignment_service import is_deadline_passed
from app.services.file_storage import resolve_upload_path, save_upload
from app.services.result_service import build_session_result

router = APIRouter(prefix="/tests", tags=["tests"])


def _get_session_by_token(db: Session, access_token: str) -> TestSession:
    session = (
        db.query(TestSession)
        .options(
            joinedload(TestSession.test).joinedload(Test.questions).joinedload(Question.answer_options),
            joinedload(TestSession.session_answers),
        )
        .filter(TestSession.access_token == access_token)
        .first()
    )
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test session not found")
    return session


def _ensure_session_active(session: TestSession) -> None:
    if session.status in (SessionStatus.FINISHED, SessionStatus.PENDING_REVIEW):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Test session is already submitted",
        )
    if is_deadline_passed(session):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Дедлайн прохождения теста истёк",
        )


@router.get("", response_model=list[TestListItem])
def list_tests(
    db: Session = Depends(get_db),
    _: str = Depends(get_current_client),
) -> list[TestListItem]:
    tests = db.query(Test).order_by(Test.id).all()
    return [
        TestListItem(id=t.id, title=t.title, description=t.description) for t in tests
    ]


@router.get("/files/{access_token}/{question_id}")
def download_answer_file(access_token: str, question_id: int, db: Session = Depends(get_db)):
    session = _get_session_by_token(db, access_token)
    answer = (
        db.query(SessionAnswer)
        .filter(SessionAnswer.session_id == session.id, SessionAnswer.question_id == question_id)
        .first()
    )
    if answer is None or not answer.file_path:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found")
    path = resolve_upload_path(answer.file_path)
    if not path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found")
    return FileResponse(path, filename=answer.file_name or path.name, media_type=answer.file_mime or "application/octet-stream")


@router.get("/{access_token}/result", response_model=TestResultResponse)
def get_test_result(access_token: str, db: Session = Depends(get_db)) -> TestResultResponse:
    session = _get_session_by_token(db, access_token)
    try:
        data = build_session_result(db, session)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return TestResultResponse(
        score=data["score"],
        passed=data["passed"],
        finished_at=data["finished_at"],
        certificate_url=data["certificate_url"] if data["passed"] else None,
        answers=[AnswerReviewItem(**a) for a in data["answers"]],
    )


@router.get("/{access_token}", response_model=TestPublicResponse)
def get_test_by_token(access_token: str, db: Session = Depends(get_db)) -> TestPublicResponse:
    session = _get_session_by_token(db, access_token)
    _ensure_session_active(session)

    if session.status == SessionStatus.CREATED:
        session.status = SessionStatus.IN_PROGRESS
        session.started_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(session)

    test = session.test
    questions = sorted(test.questions, key=lambda q: q.id)
    return TestPublicResponse(
        test_id=test.id,
        title=test.title,
        description=test.description,
        time_limit_minutes=test.time_limit_minutes,
        session_status=session.status.value,
        deadline_at=session.deadline_at,
        questions=[
            QuestionPublic(
                id=q.id,
                text=q.text,
                type=q.type.value,
                options=[
                    AnswerOptionPublic(id=o.id, text=o.text)
                    for o in sorted(q.answer_options, key=lambda o: o.id)
                ]
                if q.type not in (QuestionType.TEXT_INPUT, QuestionType.FILE_UPLOAD)
                else [],
            )
            for q in questions
        ],
    )


@router.post("/{access_token}/upload/{question_id}", response_model=FileUploadResponse)
async def upload_answer_file(
    access_token: str,
    question_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> FileUploadResponse:
    session = _get_session_by_token(db, access_token)
    _ensure_session_active(session)

    questions = {q.id: q for q in session.test.questions}
    question = questions.get(question_id)
    if question is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Question not found")
    if question.type != QuestionType.FILE_UPLOAD:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Question is not file upload type")

    rel_path, original_name, mime = save_upload(session.id, question_id, file)
    existing = (
        db.query(SessionAnswer)
        .filter(SessionAnswer.session_id == session.id, SessionAnswer.question_id == question_id)
        .first()
    )
    if existing:
        existing.file_path = rel_path
        existing.file_name = original_name
        existing.file_mime = mime
        existing.is_correct = None
    else:
        db.add(
            SessionAnswer(
                session_id=session.id,
                question_id=question_id,
                file_path=rel_path,
                file_name=original_name,
                file_mime=mime,
                is_correct=None,
            )
        )

    if session.status == SessionStatus.CREATED:
        session.status = SessionStatus.IN_PROGRESS
        session.started_at = datetime.now(timezone.utc)

    db.commit()
    return FileUploadResponse(question_id=question_id, file_name=original_name)


@router.post("/{access_token}/submit", response_model=TestSubmitResponse)
def submit_test(
    access_token: str,
    body: TestSubmitRequest,
    db: Session = Depends(get_db),
) -> TestSubmitResponse:
    session = (
        db.query(TestSession)
        .options(
            joinedload(TestSession.test).joinedload(Test.questions).joinedload(Question.answer_options),
            joinedload(TestSession.session_answers),
        )
        .filter(TestSession.access_token == access_token)
        .first()
    )
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test session not found")

    _ensure_session_active(session)

    if session.status == SessionStatus.CREATED:
        session.status = SessionStatus.IN_PROGRESS
        session.started_at = datetime.now(timezone.utc)

    questions = {q.id: q for q in session.test.questions}
    if not questions:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Test has no questions")

    existing_answers = {a.question_id: a for a in session.session_answers}
    submitted_question_ids: set[int] = set()
    has_manual_review = False
    now = datetime.now(timezone.utc)

    for answer in body.answers:
        if answer.question_id not in questions:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Question {answer.question_id} does not belong to this test",
            )
        if answer.question_id in submitted_question_ids:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Duplicate answer for question {answer.question_id}",
            )
        submitted_question_ids.add(answer.question_id)

        question = questions[answer.question_id]

        if question.type == QuestionType.TEXT_INPUT:
            text = (answer.text_answer or "").strip()
            if not text:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Text answer required for question {answer.question_id}",
                )
            db.add(
                SessionAnswer(
                    session_id=session.id,
                    question_id=answer.question_id,
                    text_answer=text,
                    is_correct=None,
                )
            )
            has_manual_review = True
            continue

        if question.type == QuestionType.FILE_UPLOAD:
            uploaded = existing_answers.get(answer.question_id)
            if uploaded is None or not uploaded.file_path:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Upload file for question {answer.question_id}",
                )
            has_manual_review = True
            continue

        if answer.selected_option_id is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Option required for question {answer.question_id}",
            )

        valid_option_ids = {o.id for o in question.answer_options}
        if answer.selected_option_id not in valid_option_ids:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Option {answer.selected_option_id} is not valid for question {answer.question_id}",
            )

        option = next(o for o in question.answer_options if o.id == answer.selected_option_id)
        db.add(
            SessionAnswer(
                session_id=session.id,
                question_id=answer.question_id,
                selected_option_id=answer.selected_option_id,
                is_correct=option.is_correct,
            )
        )

    file_questions = [q.id for q in questions.values() if q.type == QuestionType.FILE_UPLOAD]
    json_question_ids = {a.question_id for a in body.answers}
    all_required = set(questions.keys())
    answered = json_question_ids | {qid for qid in file_questions if existing_answers.get(qid) and existing_answers[qid].file_path}

    if answered != all_required:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Answer all questions before submitting",
        )

    if has_manual_review:
        session.status = SessionStatus.PENDING_REVIEW
        session.finished_at = now
        db.commit()
        return TestSubmitResponse(
            pending_review=True,
            message="Ответы отправлены на проверку администратору",
        )

    correct_count = sum(
        1
        for a in body.answers
        if questions[a.question_id].type in (QuestionType.SINGLE_CHOICE, QuestionType.MULTI_CHOICE)
        and a.selected_option_id is not None
        and next(o for o in questions[a.question_id].answer_options if o.id == a.selected_option_id).is_correct
    )
    total_questions = len(questions)
    score = round((correct_count / total_questions) * 100, 2) if total_questions else 0.0
    passed = score >= settings.PASS_THRESHOLD

    session.status = SessionStatus.FINISHED
    session.finished_at = now
    db.add(Result(session_id=session.id, score=score, passed=passed))
    db.commit()

    result_url = f"{settings.BASE_URL}/result/{access_token}"
    cert_url = f"{settings.BASE_URL}/certificates/{access_token}.pdf" if passed else None
    return TestSubmitResponse(
        score=score,
        passed=passed,
        result_url=result_url,
        certificate_url=cert_url,
    )
