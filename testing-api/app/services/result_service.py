from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.models import Question, QuestionType, SessionAnswer, SessionStatus, Test, TestSession


def build_session_result(db: Session, session: TestSession) -> dict:
    session = (
        db.query(TestSession)
        .options(
            joinedload(TestSession.result),
            joinedload(TestSession.test).joinedload(Test.questions).joinedload(Question.answer_options),
            joinedload(TestSession.session_answers).joinedload(SessionAnswer.question),
        )
        .filter(TestSession.id == session.id)
        .first()
    )
    if session is None:
        raise ValueError("Сессия не найдена")
    if session.status != SessionStatus.FINISHED or session.result is None:
        raise ValueError("Тест ещё не завершён")

    answer_map = {a.question_id: a for a in session.session_answers}
    items = []

    for question in sorted(session.test.questions, key=lambda q: q.id):
        answer = answer_map.get(question.id)
        item = {
            "question_id": question.id,
            "question_text": question.text,
            "question_type": question.type.value,
            "is_correct": answer.is_correct if answer else False,
            "selected_option_text": None,
            "correct_option_text": None,
            "text_answer": None,
            "file_name": None,
            "file_url": None,
        }

        if question.type in (QuestionType.SINGLE_CHOICE, QuestionType.MULTI_CHOICE):
            if answer and answer.selected_option_id:
                selected = next((o for o in question.answer_options if o.id == answer.selected_option_id), None)
                item["selected_option_text"] = selected.text if selected else None
            correct = next((o for o in question.answer_options if o.is_correct), None)
            item["correct_option_text"] = correct.text if correct else None
        elif question.type == QuestionType.TEXT_INPUT:
            item["text_answer"] = answer.text_answer if answer else None
        elif question.type == QuestionType.FILE_UPLOAD:
            if answer and answer.file_name:
                item["file_name"] = answer.file_name
                item["file_url"] = f"/api/v1/tests/files/{session.access_token}/{question.id}"

        items.append(item)

    return {
        "score": session.result.score,
        "passed": session.result.passed,
        "finished_at": session.finished_at,
        "certificate_url": f"{settings.BASE_URL}/certificates/{session.access_token}.pdf",
        "answers": items,
    }
