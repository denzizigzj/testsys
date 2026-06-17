from datetime import datetime



from pydantic import BaseModel, Field





class TestSessionCreate(BaseModel):

    employee_telegram_id: int

    test_id: int





class TestSessionCreateResponse(BaseModel):

    session_id: int

    access_token: str

    test_url: str





class TestSessionInfo(BaseModel):

    session_id: int

    status: str

    employee_telegram_id: int

    employee_fio: str

    test_id: int

    test_title: str

    started_at: datetime | None

    finished_at: datetime | None

    deadline_at: datetime | None = None

    test_url: str | None = None





class AnswerReviewItem(BaseModel):

    question_id: int

    question_text: str

    question_type: str

    is_correct: bool | None

    selected_option_text: str | None = None

    correct_option_text: str | None = None

    text_answer: str | None = None

    file_name: str | None = None

    file_url: str | None = None





class SessionResultResponse(BaseModel):

    score: float

    passed: bool

    finished_at: datetime

    certificate_url: str | None = None

    answers: list[AnswerReviewItem] = Field(default_factory=list)

