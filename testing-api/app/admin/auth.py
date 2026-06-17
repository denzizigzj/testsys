from fastapi import Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session
from starlette.status import HTTP_303_SEE_OTHER

from app.core.config import settings
from app.models import AdminRole, AdminUser
from app.services.rbac import has_permission, verify_password


def login_admin(request: Request, db: Session, username: str, password: str) -> bool:
    user = db.query(AdminUser).filter(AdminUser.username == username, AdminUser.is_active.is_(True)).first()
    if user and verify_password(password, user.password_hash):
        request.session["admin"] = True
        request.session["admin_user_id"] = user.id
        request.session["admin_username"] = user.username
        request.session["admin_role"] = user.role.value
        request.session["admin_department_id"] = user.department_id
        return True

    if username == settings.ADMIN_USERNAME and password == settings.ADMIN_PASSWORD:
        request.session["admin"] = True
        request.session["admin_user_id"] = None
        request.session["admin_username"] = username
        request.session["admin_role"] = AdminRole.ADMIN.value
        request.session["admin_department_id"] = None
        return True
    return False


def logout_admin(request: Request) -> None:
    request.session.clear()


def is_admin(request: Request) -> bool:
    return bool(request.session.get("admin"))


def get_admin_role(request: Request) -> AdminRole:
    raw = request.session.get("admin_role", AdminRole.ADMIN.value)
    return AdminRole(raw)


def get_admin_department_id(request: Request) -> int | None:
    return request.session.get("admin_department_id")


def require_admin(request: Request) -> RedirectResponse | None:
    if not is_admin(request):
        return RedirectResponse(url="/admin/login", status_code=HTTP_303_SEE_OTHER)
    return None


def require_permission(request: Request, permission: str) -> RedirectResponse | None:
    if redirect := require_admin(request):
        return redirect
    role = get_admin_role(request)
    if not has_permission(role, permission):
        return RedirectResponse(url="/admin?error=forbidden", status_code=HTTP_303_SEE_OTHER)
    return None


def session_department_filter(request: Request):
    role = get_admin_role(request)
    if role == AdminRole.DEPARTMENT_HEAD:
        return get_admin_department_id(request)
    return None
