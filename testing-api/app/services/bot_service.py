from datetime import datetime, timezone

from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.models import (
    AdminRole,
    AdminUser,
    BotUserState,
    Employee,
    Result,
    SessionStatus,
    TestSession,
)
from app.schemas.bot import (
    AssignedTestItem,
    BotPermissions,
    BotProfileResponse,
    EmployeeListItem,
    ReportSummary,
)
from app.services.admin_service import assign_test
from app.services.assignment_service import is_deadline_passed
from app.services.rbac import has_permission, role_label


ACTIVE_STATUSES = (SessionStatus.CREATED, SessionStatus.IN_PROGRESS)


def _ensure_employee(db: Session, telegram_id: int, fio: str | None = None) -> Employee:
    employee = db.query(Employee).filter(Employee.telegram_id == telegram_id).first()
    if employee is None:
        display = fio or f"Сотрудник {telegram_id}"
        employee = Employee(telegram_id=telegram_id, fio=display)
        db.add(employee)
        db.commit()
        db.refresh(employee)
    elif fio and employee.fio.startswith("Сотрудник "):
        employee.fio = fio
        db.commit()
        db.refresh(employee)
    return employee


def resolve_admin(db: Session, telegram_id: int) -> AdminUser | None:
    return (
        db.query(AdminUser)
        .options(joinedload(AdminUser.department))
        .filter(AdminUser.telegram_id == telegram_id, AdminUser.is_active.is_(True))
        .first()
    )


def _permissions_for_role(role: AdminRole | None) -> BotPermissions:
    if role is None:
        return BotPermissions()
    return BotPermissions(
        view_employees=has_permission(role, "employees.view"),
        view_reports=has_permission(role, "dashboard.view"),
        assign_tests=has_permission(role, "assign.single"),
        export_results=has_permission(role, "export"),
        view_all_departments=role in (AdminRole.ADMIN, AdminRole.HR, AdminRole.AUDITOR),
    )


def get_bot_profile(db: Session, telegram_id: int, fio: str | None = None) -> BotProfileResponse:
    admin = resolve_admin(db, telegram_id)
    employee = _ensure_employee(db, telegram_id, fio)

    if admin:
        dept_name = admin.department.name if admin.department else None
        return BotProfileResponse(
            telegram_id=telegram_id,
            fio=employee.fio,
            role=admin.role.value,
            role_label=role_label(admin.role),
            department_id=admin.department_id,
            department_name=dept_name,
            permissions=_permissions_for_role(admin.role),
        )

    dept_name = employee.department_ref.name if employee.department_ref else employee.department
    return BotProfileResponse(
        telegram_id=telegram_id,
        fio=employee.fio,
        role="employee",
        role_label="Сотрудник",
        department_id=employee.department_id,
        department_name=dept_name,
        permissions=BotPermissions(),
    )


def get_department_filter(db: Session, telegram_id: int) -> int | None:
    admin = resolve_admin(db, telegram_id)
    if admin is None:
        return None
    if admin.role in (AdminRole.ADMIN, AdminRole.HR, AdminRole.AUDITOR):
        return None
    if admin.role == AdminRole.DEPARTMENT_HEAD:
        return admin.department_id
    return None


def require_manager(db: Session, telegram_id: int, permission: str) -> AdminUser:
    admin = resolve_admin(db, telegram_id)
    if admin is None or not has_permission(admin.role, permission):
        raise PermissionError("Недостаточно прав")
    return admin


def get_bot_state(db: Session, telegram_id: int) -> BotUserState:
    state = db.query(BotUserState).filter(BotUserState.telegram_id == telegram_id).first()
    if state is None:
        state = BotUserState(telegram_id=telegram_id, section="main")
        db.add(state)
        db.commit()
        db.refresh(state)
    return state


def set_bot_state(db: Session, telegram_id: int, section: str) -> BotUserState:
    state = get_bot_state(db, telegram_id)
    state.section = section
    state.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(state)
    return state


def list_assigned_tests(db: Session, telegram_id: int) -> list[AssignedTestItem]:
    employee = db.query(Employee).filter(Employee.telegram_id == telegram_id).first()
    if employee is None:
        return []

    sessions = (
        db.query(TestSession)
        .options(joinedload(TestSession.test))
        .filter(
            TestSession.employee_id == employee.id,
            TestSession.status.in_(ACTIVE_STATUSES),
        )
        .order_by(TestSession.deadline_at.asc().nullslast(), TestSession.id.desc())
        .all()
    )

    items: list[AssignedTestItem] = []
    for session in sessions:
        test_url = f"{settings.BASE_URL}/test/{session.access_token}"
        items.append(
            AssignedTestItem(
                session_id=session.id,
                test_id=session.test.id,
                test_title=session.test.title,
                status=session.status.value,
                deadline_at=session.deadline_at,
                test_url=test_url,
                can_resume=session.status == SessionStatus.IN_PROGRESS,
            )
        )
    return items


def list_employees_for_bot(db: Session, telegram_id: int) -> list[EmployeeListItem]:
    require_manager(db, telegram_id, "employees.view")
    department_id = get_department_filter(db, telegram_id)

    employees = (
        db.query(Employee)
        .options(joinedload(Employee.department_ref), joinedload(Employee.job_role))
        .order_by(Employee.fio.asc())
    )
    if department_id is not None:
        employees = employees.filter(Employee.department_id == department_id)
    employees = employees.all()

    items: list[EmployeeListItem] = []
    for emp in employees:
        active = (
            db.query(func.count(TestSession.id))
            .filter(TestSession.employee_id == emp.id, TestSession.status.in_(ACTIVE_STATUSES))
            .scalar()
            or 0
        )
        finished = (
            db.query(func.count(TestSession.id))
            .filter(TestSession.employee_id == emp.id, TestSession.status == SessionStatus.FINISHED)
            .scalar()
            or 0
        )
        passed = (
            db.query(func.count(TestSession.id))
            .join(Result, Result.session_id == TestSession.id)
            .filter(
                TestSession.employee_id == emp.id,
                TestSession.status == SessionStatus.FINISHED,
                Result.passed.is_(True),
            )
            .scalar()
            or 0
        )
        pass_rate = round((passed / finished) * 100, 1) if finished else None
        dept = emp.department_ref.name if emp.department_ref else emp.department
        role = emp.job_role.name if emp.job_role else None
        items.append(
            EmployeeListItem(
                id=emp.id,
                telegram_id=emp.telegram_id,
                fio=emp.fio,
                department=dept,
                job_role=role,
                active_sessions=active,
                finished_sessions=finished,
                pass_rate=pass_rate,
            )
        )
    return items


def build_report_summary(db: Session, telegram_id: int) -> ReportSummary:
    admin = resolve_admin(db, telegram_id)
    if admin is None:
        employee = db.query(Employee).filter(Employee.telegram_id == telegram_id).first()
        if employee is None:
            return ReportSummary(
                total_employees=1,
                active_sessions=0,
                finished_sessions=0,
                passed_count=0,
                failed_count=0,
                pass_rate=0.0,
                overdue_count=0,
            )
        sessions = (
            db.query(TestSession)
            .options(joinedload(TestSession.result))
            .filter(TestSession.employee_id == employee.id)
            .all()
        )
        active = sum(1 for s in sessions if s.status in ACTIVE_STATUSES)
        finished = [s for s in sessions if s.status == SessionStatus.FINISHED and s.result]
        passed = sum(1 for s in finished if s.result.passed)
        failed = len(finished) - passed
        overdue = sum(1 for s in sessions if s.status in ACTIVE_STATUSES and is_deadline_passed(s))
        rate = round((passed / len(finished)) * 100, 1) if finished else 0.0
        return ReportSummary(
            total_employees=1,
            active_sessions=active,
            finished_sessions=len(finished),
            passed_count=passed,
            failed_count=failed,
            pass_rate=rate,
            overdue_count=overdue,
            department_name=employee.department_ref.name if employee.department_ref else employee.department,
        )

    require_manager(db, telegram_id, "dashboard.view")
    department_id = get_department_filter(db, telegram_id)

    emp_q = db.query(Employee)
    if department_id is not None:
        emp_q = emp_q.filter(Employee.department_id == department_id)
    total_employees = emp_q.count()

    session_q = db.query(TestSession).options(joinedload(TestSession.result), joinedload(TestSession.employee))
    if department_id is not None:
        session_q = session_q.filter(TestSession.employee.has(department_id=department_id))
    sessions = session_q.all()

    active = sum(1 for s in sessions if s.status in ACTIVE_STATUSES)
    finished = [s for s in sessions if s.status == SessionStatus.FINISHED and s.result]
    passed = sum(1 for s in finished if s.result.passed)
    failed = len(finished) - passed
    overdue = sum(1 for s in sessions if s.status in ACTIVE_STATUSES and is_deadline_passed(s))
    rate = round((passed / len(finished)) * 100, 1) if finished else 0.0

    dept_name = None
    if department_id is not None:
        from app.models import Department

        dept = db.query(Department).filter(Department.id == department_id).first()
        dept_name = dept.name if dept else None

    return ReportSummary(
        total_employees=total_employees,
        active_sessions=active,
        finished_sessions=len(finished),
        passed_count=passed,
        failed_count=failed,
        pass_rate=rate,
        overdue_count=overdue,
        department_name=dept_name,
    )


def bot_assign_test(
    db: Session,
    *,
    manager_telegram_id: int,
    employee_telegram_id: int,
    test_id: int,
    fio: str | None = None,
    deadline_at: datetime | None = None,
) -> TestSession:
    require_manager(db, manager_telegram_id, "assign.single")
    return assign_test(
        db,
        telegram_id=employee_telegram_id,
        test_id=test_id,
        fio=fio,
        deadline_at=deadline_at,
    )


def get_finished_sessions_for_documents(db: Session, telegram_id: int) -> list[TestSession]:
    employee = db.query(Employee).filter(Employee.telegram_id == telegram_id).first()
    if employee is None:
        return []
    return (
        db.query(TestSession)
        .options(joinedload(TestSession.test), joinedload(TestSession.result))
        .filter(TestSession.employee_id == employee.id, TestSession.status == SessionStatus.FINISHED)
        .order_by(TestSession.finished_at.desc())
        .limit(20)
        .all()
    )


def get_session_for_telegram_user(db: Session, telegram_id: int, session_id: int) -> TestSession | None:
    employee = db.query(Employee).filter(Employee.telegram_id == telegram_id).first()
    if employee is None:
        return None
    session = (
        db.query(TestSession)
        .options(joinedload(TestSession.result), joinedload(TestSession.test), joinedload(TestSession.employee))
        .filter(TestSession.id == session_id, TestSession.employee_id == employee.id)
        .first()
    )
    return session
