from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.security import get_current_client
from app.db.session import get_db
from app.models import SessionStatus, Test
from app.schemas.bot import (
    AssignedTestItem,
    BotAssignRequest,
    BotProfileResponse,
    BotStateResponse,
    BotStateUpdate,
    EmployeeListItem,
    ReportSummary,
)
from app.services.bot_service import (
    bot_assign_test,
    build_report_summary,
    get_bot_profile,
    get_bot_state,
    get_department_filter,
    get_session_for_telegram_user,
    list_assigned_tests,
    list_employees_for_bot,
    require_manager,
    set_bot_state,
)
from app.services.certificate_service import generate_certificate_pdf
from app.services.export_service import export_sessions_pdf, export_sessions_xlsx
from app.services.protocol_service import generate_protocol_pdf

router = APIRouter(prefix="/bot", tags=["bot"])


@router.get("/profile/{telegram_id}", response_model=BotProfileResponse)
def bot_profile(
    telegram_id: int,
    fio: str | None = None,
    db: Session = Depends(get_db),
    _: str = Depends(get_current_client),
) -> BotProfileResponse:
    return get_bot_profile(db, telegram_id, fio=fio)


@router.get("/state/{telegram_id}", response_model=BotStateResponse)
def bot_get_state(
    telegram_id: int,
    db: Session = Depends(get_db),
    _: str = Depends(get_current_client),
) -> BotStateResponse:
    state = get_bot_state(db, telegram_id)
    return BotStateResponse(telegram_id=state.telegram_id, section=state.section)


@router.put("/state/{telegram_id}", response_model=BotStateResponse)
def bot_update_state(
    telegram_id: int,
    body: BotStateUpdate,
    db: Session = Depends(get_db),
    _: str = Depends(get_current_client),
) -> BotStateResponse:
    state = set_bot_state(db, telegram_id, body.section)
    return BotStateResponse(telegram_id=state.telegram_id, section=state.section)


@router.get("/assignments/{telegram_id}", response_model=list[AssignedTestItem])
def bot_assigned_tests(
    telegram_id: int,
    db: Session = Depends(get_db),
    _: str = Depends(get_current_client),
) -> list[AssignedTestItem]:
    return list_assigned_tests(db, telegram_id)


@router.get("/employees/{telegram_id}", response_model=list[EmployeeListItem])
def bot_employees(
    telegram_id: int,
    db: Session = Depends(get_db),
    _: str = Depends(get_current_client),
) -> list[EmployeeListItem]:
    try:
        return list_employees_for_bot(db, telegram_id)
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


@router.get("/reports/{telegram_id}", response_model=ReportSummary)
def bot_reports(
    telegram_id: int,
    db: Session = Depends(get_db),
    _: str = Depends(get_current_client),
) -> ReportSummary:
    return build_report_summary(db, telegram_id)


@router.get("/export/{telegram_id}")
def bot_export(
    telegram_id: int,
    fmt: str = Query(default="xlsx", pattern="^(xlsx|pdf)$"),
    db: Session = Depends(get_db),
    _: str = Depends(get_current_client),
) -> Response:
    try:
        require_manager(db, telegram_id, "export")
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc

    department_id = get_department_filter(db, telegram_id)
    filters = {"department_id": department_id} if department_id else {}

    if fmt == "pdf":
        data = export_sessions_pdf(db, filters)
        filename = "otchet_sessii.pdf"
        media = "application/pdf"
    else:
        data = export_sessions_xlsx(db, filters)
        filename = "otchet_sessii.xlsx"
        media = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

    return Response(
        data,
        media_type=media,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/assign", status_code=status.HTTP_201_CREATED)
def bot_assign(
    body: BotAssignRequest,
    db: Session = Depends(get_db),
    _: str = Depends(get_current_client),
):
    try:
        session = bot_assign_test(
            db,
            manager_telegram_id=body.manager_telegram_id,
            employee_telegram_id=body.employee_telegram_id,
            test_id=body.test_id,
            fio=body.fio,
            deadline_at=body.deadline_at,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    from app.core.config import settings

    return {
        "session_id": session.id,
        "test_url": f"{settings.BASE_URL}/test/{session.access_token}",
    }


@router.get("/sessions/{telegram_id}/{session_id}/certificate")
def bot_certificate_pdf(
    telegram_id: int,
    session_id: int,
    db: Session = Depends(get_db),
    _: str = Depends(get_current_client),
) -> Response:
    session = get_session_for_telegram_user(db, telegram_id, session_id)
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Сессия не найдена")
    if session.status != SessionStatus.FINISHED or session.result is None or not session.result.passed:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Сертификат недоступен")

    pdf = generate_certificate_pdf(db, session)
    return Response(
        pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="certificate_{session_id}.pdf"'},
    )


@router.get("/sessions/{telegram_id}/{session_id}/protocol")
def bot_protocol_pdf(
    telegram_id: int,
    session_id: int,
    db: Session = Depends(get_db),
    _: str = Depends(get_current_client),
) -> Response:
    session = get_session_for_telegram_user(db, telegram_id, session_id)
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Сессия не найдена")
    try:
        pdf = generate_protocol_pdf(db, session)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return Response(
        pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="protocol_{session_id}.pdf"'},
    )


@router.get("/tests", response_model=list[dict])
def bot_list_tests(
    db: Session = Depends(get_db),
    _: str = Depends(get_current_client),
) -> list[dict]:
    tests = db.query(Test).order_by(Test.id.desc()).all()
    return [{"id": t.id, "title": t.title, "description": t.description} for t in tests]
