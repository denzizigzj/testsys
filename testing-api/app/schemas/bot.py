from datetime import datetime

from pydantic import BaseModel, Field


class BotPermissions(BaseModel):
    view_employees: bool = False
    view_reports: bool = False
    assign_tests: bool = False
    export_results: bool = False
    view_all_departments: bool = False


class BotProfileResponse(BaseModel):
    telegram_id: int
    fio: str
    role: str
    role_label: str
    department_id: int | None = None
    department_name: str | None = None
    permissions: BotPermissions


class BotStateResponse(BaseModel):
    telegram_id: int
    section: str


class BotStateUpdate(BaseModel):
    section: str = Field(max_length=64)


class AssignedTestItem(BaseModel):
    session_id: int
    test_id: int
    test_title: str
    status: str
    deadline_at: datetime | None
    test_url: str
    can_resume: bool


class EmployeeListItem(BaseModel):
    id: int
    telegram_id: int
    fio: str
    department: str | None
    job_role: str | None
    active_sessions: int = 0
    finished_sessions: int = 0
    pass_rate: float | None = None


class ReportSummary(BaseModel):
    total_employees: int
    active_sessions: int
    finished_sessions: int
    passed_count: int
    failed_count: int
    pass_rate: float
    overdue_count: int
    department_name: str | None = None


class BotAssignRequest(BaseModel):
    manager_telegram_id: int
    employee_telegram_id: int
    test_id: int
    fio: str | None = None
    deadline_at: datetime | None = None
