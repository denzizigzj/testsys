from datetime import datetime



from pydantic import BaseModel, Field





class TestListItem(BaseModel):

    id: int

    title: str

    description: str | None





class AnswerOptionPublic(BaseModel):

    id: int

    text: str





class QuestionPublic(BaseModel):

    id: int

    text: str

    type: str

    options: list[AnswerOptionPublic] = Field(default_factory=list)





class TestPublicResponse(BaseModel):

    test_id: int

    title: str

    description: str | None

    time_limit_minutes: int

    session_status: str

    deadline_at: datetime | None = None

    questions: list[QuestionPublic]





class AnswerSubmit(BaseModel):

    question_id: int

    selected_option_id: int | None = None

    text_answer: str | None = None





class TestSubmitRequest(BaseModel):

    answers: list[AnswerSubmit]





class TestSubmitResponse(BaseModel):

    score: float | None = None

    passed: bool | None = None

    pending_review: bool = False

    message: str | None = None

    result_url: str | None = None

    certificate_url: str | None = None





class FileUploadResponse(BaseModel):

    question_id: int

    file_name: str

    message: str = "Файл загружен"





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





class TestResultResponse(BaseModel):

    score: float

    passed: bool

    finished_at: datetime

    certificate_url: str | None = None

    answers: list[AnswerReviewItem] = Field(default_factory=list)

