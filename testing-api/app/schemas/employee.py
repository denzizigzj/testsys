from datetime import datetime

from pydantic import BaseModel


class EmployeeHistoryItem(BaseModel):
    session_id: int
    test_id: int
    test_title: str
    status: str
    score: float | None
    passed: bool | None
    started_at: datetime | None
    finished_at: datetime | None
