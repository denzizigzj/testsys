from pathlib import Path

import json

from datetime import datetime



from fastapi import APIRouter, Depends, File, Form, Request, UploadFile

from fastapi.responses import HTMLResponse, RedirectResponse, Response

from fastapi.templating import Jinja2Templates

from sqlalchemy.orm import Session, joinedload

from starlette.status import HTTP_303_SEE_OTHER



from app.admin.auth import (

    get_admin_role,

    require_admin,

    require_permission,

    session_department_filter,

)

from app.core.config import settings

from app.core.labels import SESSION_STATUS_LABELS, question_type_label, session_status_label

from app.db.session import get_db

from app.models import AdminRole, AdminUser, Department, Employee, JobRole, QuestionType, SessionStatus, Test

from app.services.admin_service import (

    assign_test,

    create_preview_session,

    create_test,

    delete_test,

    get_dashboard_stats,

    get_session_for_review,

    get_test_detail,

    get_test_mode,

    list_departments,

    list_employees,

    list_job_roles,

    list_sessions,

    list_test_sessions,

    submit_manual_review,

)

from app.services.assignment_service import create_group_assignment

from app.services.certificate_service import generate_certificate_pdf, get_org_settings

from app.services.export_service import export_sessions_pdf, export_sessions_xlsx

from app.services.file_storage import uploads_root

from app.services.rbac import has_permission, role_label

from app.admin.auth import is_admin, login_admin, logout_admin



router = APIRouter(prefix="/admin", tags=["admin"])

templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / "templates"))





def _admin_ctx(request: Request, active: str, **extra):

    role = get_admin_role(request) if is_admin(request) else AdminRole.ADMIN

    return {

        "request": request,

        "active": active,

        "base_url": settings.BASE_URL,

        "status_label": session_status_label,

        "question_type_label": question_type_label,

        "status_labels": SESSION_STATUS_LABELS,

        "admin_role": role,

        "admin_role_label": role_label(role),

        "can": lambda perm: has_permission(role, perm),

        **extra,

    }





@router.get("/login", response_class=HTMLResponse)

def login_page(request: Request):

    if is_admin(request):

        return RedirectResponse("/admin", status_code=HTTP_303_SEE_OTHER)

    return templates.TemplateResponse("admin/login.html", {"request": request})





@router.post("/login")

def login_submit(

    request: Request,

    db: Session = Depends(get_db),

    username: str = Form(...),

    password: str = Form(...),

):

    if login_admin(request, db, username, password):

        return RedirectResponse("/admin", status_code=HTTP_303_SEE_OTHER)

    return templates.TemplateResponse(

        "admin/login.html",

        {"request": request, "error": "Неверный логин или пароль"},

        status_code=401,

    )





@router.get("/logout")

def logout(request: Request):

    logout_admin(request)

    return RedirectResponse("/admin/login", status_code=HTTP_303_SEE_OTHER)





@router.get("", response_class=HTMLResponse)

def dashboard(request: Request, db: Session = Depends(get_db)):

    if redirect := require_permission(request, "dashboard.view"):

        return redirect

    stats = get_dashboard_stats(db)

    dept_filter = session_department_filter(request)

    recent = list_sessions(db, limit=8, department_id=dept_filter)

    pending = list_sessions(db, limit=5, status=SessionStatus.PENDING_REVIEW, department_id=dept_filter)

    return templates.TemplateResponse(

        "admin/dashboard.html",

        _admin_ctx(request, "dashboard", stats=stats, sessions=recent, pending_sessions=pending),

    )





@router.get("/tests", response_class=HTMLResponse)

def tests_list(request: Request, db: Session = Depends(get_db)):

    if redirect := require_permission(request, "tests.view"):

        return redirect

    tests = (

        db.query(Test)

        .options(joinedload(Test.questions))

        .order_by(Test.id.desc())

        .all()

    )

    return templates.TemplateResponse(

        "admin/tests_list.html",

        _admin_ctx(request, "tests", tests=tests, get_test_mode=get_test_mode),

    )





@router.get("/tests/new", response_class=HTMLResponse)

def test_new_page(request: Request):

    if redirect := require_permission(request, "tests.create"):

        return redirect

    return templates.TemplateResponse("admin/test_form.html", _admin_ctx(request, "test_new"))





def _validate_questions(questions: list[dict]) -> None:

    if not questions:

        raise ValueError("Добавьте хотя бы один вопрос")

    for q in questions:

        if not q.get("text", "").strip():

            raise ValueError("Текст вопроса не может быть пустым")

        q_type = q.get("type", "single_choice")

        if q_type == "text_input":

            if not (q.get("reference_answer") or "").strip():

                raise ValueError("Для свободного ответа укажите эталонный ответ для проверки")

            continue

        if q_type == "file_upload":

            continue

        correct = [o for o in q.get("options", []) if o.get("is_correct")]

        if len(correct) != 1:

            raise ValueError("У вопроса с вариантами должен быть ровно один правильный ответ")





@router.post("/tests/new")

async def test_create(

    request: Request,

    db: Session = Depends(get_db),

    title: str = Form(...),

    description: str = Form(""),

    time_limit_minutes: int = Form(30),

    questions_json: str = Form(...),

):

    if redirect := require_permission(request, "tests.create"):

        return redirect

    try:

        questions = json.loads(questions_json)

        _validate_questions(questions)

        create_test(

            db,

            title=title.strip(),

            description=description.strip() or None,

            time_limit_minutes=time_limit_minutes,

            questions=questions,

        )

    except (json.JSONDecodeError, ValueError) as exc:

        return templates.TemplateResponse(

            "admin/test_form.html",

            _admin_ctx(request, "test_new", error=str(exc)),

            status_code=400,

        )

    return RedirectResponse("/admin/tests?msg=created", status_code=HTTP_303_SEE_OTHER)





@router.get("/tests/{test_id}", response_class=HTMLResponse)

def test_detail(request: Request, test_id: int, db: Session = Depends(get_db)):

    if redirect := require_permission(request, "tests.view"):

        return redirect

    test = get_test_detail(db, test_id)

    if test is None:

        return RedirectResponse("/admin/tests", status_code=HTTP_303_SEE_OTHER)

    test_sessions = list_test_sessions(db, test_id)

    mode = get_test_mode(test)

    mode_labels = {"auto": "Автоматическая проверка", "manual": "Ручная проверка", "mixed": "Смешанный"}

    return templates.TemplateResponse(

        "admin/test_detail.html",

        _admin_ctx(

            request,

            "tests",

            test=test,

            test_sessions=test_sessions,

            test_mode=mode,

            test_mode_label=mode_labels.get(mode, mode),

            preview_token=request.query_params.get("preview_token"),

        ),

    )





@router.post("/tests/{test_id}/preview")

def test_preview(request: Request, test_id: int, db: Session = Depends(get_db)):

    if redirect := require_permission(request, "tests.view"):

        return redirect

    test = get_test_detail(db, test_id)

    if test is None:

        return RedirectResponse("/admin/tests", status_code=HTTP_303_SEE_OTHER)

    session = create_preview_session(db, test_id)

    return RedirectResponse(

        f"/admin/tests/{test_id}?preview_token={session.access_token}",

        status_code=HTTP_303_SEE_OTHER,

    )





@router.post("/tests/{test_id}/delete")

def test_delete(request: Request, test_id: int, db: Session = Depends(get_db)):

    if redirect := require_permission(request, "tests.delete"):

        return redirect

    delete_test(db, test_id)

    return RedirectResponse("/admin/tests?msg=deleted", status_code=HTTP_303_SEE_OTHER)





@router.get("/assign", response_class=HTMLResponse)

def assign_page(request: Request, db: Session = Depends(get_db)):

    if redirect := require_permission(request, "assign.single"):

        return redirect

    tests = db.query(Test).order_by(Test.title).all()

    departments = list_departments(db)

    return templates.TemplateResponse(

        "admin/assign.html",

        _admin_ctx(request, "assign", tests=tests, departments=departments),

    )





@router.post("/assign")

def assign_submit(

    request: Request,

    db: Session = Depends(get_db),

    telegram_id: int = Form(...),

    test_id: int = Form(...),

    fio: str = Form(""),

    department: str = Form(""),

    department_id: int | None = Form(default=None),

    deadline_at: str = Form(""),

):

    if redirect := require_permission(request, "assign.single"):

        return redirect

    deadline = None

    if deadline_at.strip():

        deadline = datetime.fromisoformat(deadline_at)

    try:

        session = assign_test(

            db,

            telegram_id=telegram_id,

            test_id=test_id,

            fio=fio.strip() or None,

            department=department.strip() or None,

            department_id=department_id or None,

            deadline_at=deadline,

        )

        test_url = f"{settings.BASE_URL}/test/{session.access_token}"

    except ValueError as exc:

        tests = db.query(Test).order_by(Test.title).all()

        return templates.TemplateResponse(

            "admin/assign.html",

            _admin_ctx(request, "assign", tests=tests, departments=list_departments(db), error=str(exc)),

            status_code=400,

        )

    return templates.TemplateResponse(

        "admin/assign.html",

        _admin_ctx(

            request,

            "assign",

            tests=db.query(Test).order_by(Test.title).all(),

            departments=list_departments(db),

            message=f"Аудит назначен! Сессия #{session.id}",

            test_url=test_url,

            session_id=session.id,

        ),

    )





@router.get("/assign-group", response_class=HTMLResponse)

def assign_group_page(request: Request, db: Session = Depends(get_db)):

    if redirect := require_permission(request, "assign.group"):

        return redirect

    return templates.TemplateResponse(

        "admin/assign_group.html",

        _admin_ctx(

            request,

            "assign_group",

            tests=db.query(Test).order_by(Test.title).all(),

            departments=list_departments(db),

            roles=list_job_roles(db),

        ),

    )





@router.post("/assign-group")

def assign_group_submit(

    request: Request,

    db: Session = Depends(get_db),

    test_id: int = Form(...),

    department_id: str = Form(""),

    role_id: str = Form(""),

    deadline_at: str = Form(""),

):

    if redirect := require_permission(request, "assign.group"):

        return redirect

    dept_id = int(department_id) if department_id.strip() else None

    r_id = int(role_id) if role_id.strip() else None

    deadline = datetime.fromisoformat(deadline_at) if deadline_at.strip() else None

    admin_id = request.session.get("admin_user_id")



    role = get_admin_role(request)

    if role == AdminRole.DEPARTMENT_HEAD:

        dept_id = session_department_filter(request)



    try:

        assignment, count = create_group_assignment(

            db,

            test_id=test_id,

            department_id=dept_id,

            role_id=r_id,

            deadline_at=deadline,

            created_by_id=admin_id,

        )

    except ValueError as exc:

        return templates.TemplateResponse(

            "admin/assign_group.html",

            _admin_ctx(

                request,

                "assign_group",

                tests=db.query(Test).order_by(Test.title).all(),

                departments=list_departments(db),

                roles=list_job_roles(db),

                error=str(exc),

            ),

            status_code=400,

        )

    return RedirectResponse(

        f"/admin/assign-group?msg=created&count={count}&id={assignment.id}",

        status_code=HTTP_303_SEE_OTHER,

    )





@router.get("/export/sessions")

def export_sessions(

    request: Request,

    db: Session = Depends(get_db),

    format: str = "xlsx",

    test_id: str = "",

    status: str = "",

    department_id: str = "",

    date_from: str = "",

    date_to: str = "",

):

    if redirect := require_permission(request, "export"):

        return redirect



    filters: dict = {}

    if test_id.strip():

        filters["test_id"] = int(test_id)

    if status.strip():

        filters["status"] = status

    dept = int(department_id) if department_id.strip() else session_department_filter(request)

    if dept:

        filters["department_id"] = dept

    if date_from.strip():

        filters["date_from"] = datetime.fromisoformat(date_from)

    if date_to.strip():

        filters["date_to"] = datetime.fromisoformat(date_to)



    if format == "pdf":

        content = export_sessions_pdf(db, filters)

        return Response(content, media_type="application/pdf", headers={"Content-Disposition": "attachment; filename=sessions.pdf"})

    content = export_sessions_xlsx(db, filters)

    return Response(

        content,

        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",

        headers={"Content-Disposition": "attachment; filename=sessions.xlsx"},

    )





@router.get("/settings", response_class=HTMLResponse)

def settings_page(request: Request, db: Session = Depends(get_db)):

    if redirect := require_permission(request, "settings"):

        return redirect

    org = get_org_settings(db)

    return templates.TemplateResponse("admin/settings.html", _admin_ctx(request, "settings", org=org))





@router.post("/settings")

async def settings_submit(

    request: Request,

    db: Session = Depends(get_db),

    company_name: str = Form(...),

    logo: UploadFile | None = File(None),

    signature: UploadFile | None = File(None),

):

    if redirect := require_permission(request, "settings"):

        return redirect

    org = get_org_settings(db)

    org.company_name = company_name.strip()

    assets_dir = uploads_root() / "org"

    assets_dir.mkdir(parents=True, exist_ok=True)

    if logo and logo.filename:

        path = assets_dir / f"logo_{logo.filename}"

        path.write_bytes(await logo.read())

        org.logo_path = str(path)

    if signature and signature.filename:

        path = assets_dir / f"sig_{signature.filename}"

        path.write_bytes(await signature.read())

        org.signature_path = str(path)

    db.commit()

    return RedirectResponse("/admin/settings?msg=saved", status_code=HTTP_303_SEE_OTHER)





@router.get("/org", response_class=HTMLResponse)

def org_page(request: Request, db: Session = Depends(get_db)):

    if redirect := require_permission(request, "org.manage"):

        return redirect

    return templates.TemplateResponse(

        "admin/org.html",

        _admin_ctx(

            request,

            "org",

            departments=list_departments(db),

            roles=list_job_roles(db),

            employees=list_employees(db),

        ),

    )





@router.post("/org/department")

def org_add_department(

    request: Request,

    db: Session = Depends(get_db),

    name: str = Form(...),

):

    if redirect := require_permission(request, "org.manage"):

        return redirect

    if not db.query(Department).filter(Department.name == name.strip()).first():

        db.add(Department(name=name.strip()))

        db.commit()

    return RedirectResponse("/admin/org?msg=dept", status_code=HTTP_303_SEE_OTHER)





@router.post("/org/role")

def org_add_role(

    request: Request,

    db: Session = Depends(get_db),

    name: str = Form(...),

):

    if redirect := require_permission(request, "org.manage"):

        return redirect

    if not db.query(JobRole).filter(JobRole.name == name.strip()).first():

        db.add(JobRole(name=name.strip()))

        db.commit()

    return RedirectResponse("/admin/org?msg=role", status_code=HTTP_303_SEE_OTHER)





@router.post("/org/employee")

def org_update_employee(

    request: Request,

    db: Session = Depends(get_db),

    employee_id: int = Form(...),

    department_id: str = Form(""),

    role_id: str = Form(""),

):

    if redirect := require_permission(request, "org.manage"):

        return redirect

    emp = db.query(Employee).filter(Employee.id == employee_id).first()

    if emp:

        emp.department_id = int(department_id) if department_id.strip() else None

        emp.role_id = int(role_id) if role_id.strip() else None

        if emp.department_id:

            dept = db.query(Department).filter(Department.id == emp.department_id).first()

            if dept:

                emp.department = dept.name

        db.commit()

    return RedirectResponse("/admin/org?msg=emp", status_code=HTTP_303_SEE_OTHER)





@router.get("/sessions", response_class=HTMLResponse)

def sessions_page(request: Request, db: Session = Depends(get_db)):

    if redirect := require_permission(request, "sessions.view"):

        return redirect

    dept_filter = session_department_filter(request)

    sessions = list_sessions(db, limit=100, department_id=dept_filter)

    return templates.TemplateResponse(

        "admin/sessions.html",

        _admin_ctx(request, "sessions", sessions=sessions, departments=list_departments(db)),

    )





@router.get("/review", response_class=HTMLResponse)

def review_list(request: Request, db: Session = Depends(get_db)):

    if redirect := require_permission(request, "review"):

        return redirect

    dept_filter = session_department_filter(request)

    sessions = list_sessions(db, limit=50, status=SessionStatus.PENDING_REVIEW, department_id=dept_filter)

    return templates.TemplateResponse(

        "admin/review_list.html",

        _admin_ctx(request, "review", sessions=sessions),

    )





@router.get("/review/{session_id}", response_class=HTMLResponse)

def review_session_page(request: Request, session_id: int, db: Session = Depends(get_db)):

    if redirect := require_permission(request, "review"):

        return redirect

    session = get_session_for_review(db, session_id)

    if session is None:

        return RedirectResponse("/admin/review", status_code=HTTP_303_SEE_OTHER)

    manual_answers = [

        a for a in session.session_answers

        if a.question.type in (QuestionType.TEXT_INPUT, QuestionType.FILE_UPLOAD)

    ]

    choice_answers = [

        a for a in session.session_answers if a.question.type not in (QuestionType.TEXT_INPUT, QuestionType.FILE_UPLOAD)

    ]

    return templates.TemplateResponse(

        "admin/review_session.html",

        _admin_ctx(

            request, "review", session=session, manual_answers=manual_answers, choice_answers=choice_answers

        ),

    )





@router.post("/review/{session_id}")

async def review_session_submit(

    request: Request,

    session_id: int,

    db: Session = Depends(get_db),

):

    if redirect := require_permission(request, "review"):

        return redirect

    session = get_session_for_review(db, session_id)

    if session is None:

        return RedirectResponse("/admin/review", status_code=HTTP_303_SEE_OTHER)

    form = await request.form()

    grades: dict[int, bool] = {}

    for key, value in form.items():

        if key.startswith("answer_"):

            answer_id = int(key.replace("answer_", ""))

            grades[answer_id] = value == "1"

    try:

        result = submit_manual_review(db, session_id, grades)

        return RedirectResponse(

            f"/admin/sessions?msg=reviewed&score={result.score}",

            status_code=HTTP_303_SEE_OTHER,

        )

    except ValueError as exc:

        manual_answers = [

            a for a in session.session_answers

            if a.question.type in (QuestionType.TEXT_INPUT, QuestionType.FILE_UPLOAD)

        ]

        choice_answers = [

            a for a in session.session_answers if a.question.type not in (QuestionType.TEXT_INPUT, QuestionType.FILE_UPLOAD)

        ]

        return templates.TemplateResponse(

            "admin/review_session.html",

            _admin_ctx(

                request,

                "review",

                session=session,

                manual_answers=manual_answers,

                choice_answers=choice_answers,

                error=str(exc),

            ),

            status_code=400,

        )





@router.get("/employees", response_class=HTMLResponse)

def employees_page(request: Request, db: Session = Depends(get_db)):

    if redirect := require_permission(request, "employees.view"):

        return redirect

    dept_filter = session_department_filter(request)

    employees = list_employees(db, department_id=dept_filter)

    return templates.TemplateResponse(

        "admin/employees.html",

        _admin_ctx(request, "employees", employees=employees),

    )





@router.get("/users", response_class=HTMLResponse)

def admin_users_page(request: Request, db: Session = Depends(get_db)):

    if redirect := require_permission(request, "settings"):

        return redirect

    users = db.query(AdminUser).options(joinedload(AdminUser.department)).order_by(AdminUser.id).all()

    return templates.TemplateResponse(

        "admin/users.html",

        _admin_ctx(request, "users", users=users, departments=list_departments(db), role_labels=role_label),

    )





@router.post("/users")

def admin_users_create(

    request: Request,

    db: Session = Depends(get_db),

    username: str = Form(...),

    password: str = Form(...),

    role: str = Form(...),

    department_id: str = Form(""),

):

    if redirect := require_permission(request, "settings"):

        return redirect

    from app.services.rbac import hash_password



    if db.query(AdminUser).filter(AdminUser.username == username.strip()).first():

        return RedirectResponse("/admin/users?error=exists", status_code=HTTP_303_SEE_OTHER)

    db.add(

        AdminUser(

            username=username.strip(),

            password_hash=hash_password(password),

            role=AdminRole(role),

            department_id=int(department_id) if department_id.strip() else None,

        )

    )

    db.commit()

    return RedirectResponse("/admin/users?msg=created", status_code=HTTP_303_SEE_OTHER)

