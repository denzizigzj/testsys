import bcrypt

from app.models import AdminRole

PERMISSIONS: dict[str, set[AdminRole]] = {
    "dashboard.view": {AdminRole.ADMIN, AdminRole.HR, AdminRole.DEPARTMENT_HEAD, AdminRole.AUDITOR},
    "tests.view": {AdminRole.ADMIN, AdminRole.HR, AdminRole.DEPARTMENT_HEAD, AdminRole.AUDITOR},
    "tests.create": {AdminRole.ADMIN, AdminRole.HR},
    "tests.delete": {AdminRole.ADMIN},
    "assign.single": {AdminRole.ADMIN, AdminRole.HR, AdminRole.DEPARTMENT_HEAD},
    "assign.group": {AdminRole.ADMIN, AdminRole.HR, AdminRole.DEPARTMENT_HEAD},
    "sessions.view": {AdminRole.ADMIN, AdminRole.HR, AdminRole.DEPARTMENT_HEAD, AdminRole.AUDITOR},
    "review": {AdminRole.ADMIN, AdminRole.HR, AdminRole.AUDITOR},
    "employees.view": {AdminRole.ADMIN, AdminRole.HR, AdminRole.DEPARTMENT_HEAD},
    "employees.manage": {AdminRole.ADMIN, AdminRole.HR},
    "export": {AdminRole.ADMIN, AdminRole.HR, AdminRole.DEPARTMENT_HEAD, AdminRole.AUDITOR},
    "settings": {AdminRole.ADMIN},
    "org.manage": {AdminRole.ADMIN, AdminRole.HR},
}

ROLE_LABELS: dict[str, str] = {
    AdminRole.ADMIN.value: "Администратор",
    AdminRole.HR.value: "HR",
    AdminRole.DEPARTMENT_HEAD.value: "Руководитель отдела",
    AdminRole.AUDITOR.value: "Аудитор",
}


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode(), hashed.encode())


def has_permission(role: AdminRole, permission: str) -> bool:
    allowed = PERMISSIONS.get(permission, set())
    return role in allowed


def role_label(role: AdminRole | str) -> str:
    value = role.value if isinstance(role, AdminRole) else role
    return ROLE_LABELS.get(value, value)
