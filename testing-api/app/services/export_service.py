from datetime import datetime
from io import BytesIO

from openpyxl import Workbook
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import cm
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session, joinedload

from app.core.labels import session_status_label
from app.models import Employee, SessionStatus, TestSession
from app.services.pdf_fonts import ensure_pdf_fonts


def _session_query(db: Session, filters: dict) -> list[TestSession]:
    q = (
        db.query(TestSession)
        .options(
            joinedload(TestSession.employee).joinedload(Employee.department_ref),
            joinedload(TestSession.test),
            joinedload(TestSession.result),
        )
        .order_by(TestSession.id.desc())
    )
    if filters.get("test_id"):
        q = q.filter(TestSession.test_id == filters["test_id"])
    if filters.get("status"):
        q = q.filter(TestSession.status == SessionStatus(filters["status"]))
    if filters.get("department_id"):
        q = q.filter(TestSession.employee.has(department_id=filters["department_id"]))
    if filters.get("date_from"):
        q = q.filter(TestSession.finished_at >= filters["date_from"])
    if filters.get("date_to"):
        q = q.filter(TestSession.finished_at <= filters["date_to"])
    return q.all()


def export_sessions_xlsx(db: Session, filters: dict) -> bytes:
    sessions = _session_query(db, filters)
    wb = Workbook()
    ws = wb.active
    ws.title = "Сессии"
    ws.append(["ID", "Сотрудник", "Отдел", "Тест", "Статус", "Балл", "Сдан", "Дедлайн", "Завершён"])

    for s in sessions:
        dept = s.employee.department_ref.name if s.employee.department_ref else (s.employee.department or "—")
        ws.append([
            s.id,
            s.employee.fio,
            dept,
            s.test.title,
            session_status_label(s.status.value),
            s.result.score if s.result else "",
            "Да" if s.result and s.result.passed else ("Нет" if s.result else ""),
            s.deadline_at.strftime("%d.%m.%Y %H:%M") if s.deadline_at else "",
            s.finished_at.strftime("%d.%m.%Y %H:%M") if s.finished_at else "",
        ])

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def export_sessions_pdf(db: Session, filters: dict) -> bytes:
    sessions = _session_query(db, filters)
    font, font_bold = ensure_pdf_fonts()
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), rightMargin=1 * cm, leftMargin=1 * cm)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("CyrillicTitle", parent=styles["Title"], fontName=font_bold)
    elements = [Paragraph("Отчёт по сессиям AuditTest", title_style), Spacer(1, 12)]

    data = [["ID", "Сотрудник", "Отдел", "Тест", "Статус", "Балл", "Сдан"]]
    for s in sessions:
        dept = s.employee.department_ref.name if s.employee.department_ref else (s.employee.department or "—")
        data.append([
            str(s.id),
            s.employee.fio[:30],
            dept[:20],
            s.test.title[:35],
            session_status_label(s.status.value),
            f"{s.result.score}%" if s.result else "—",
            "Да" if s.result and s.result.passed else ("Нет" if s.result else "—"),
        ])

    table = Table(data, repeatRows=1)
    table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e3a5f")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), font_bold),
            ("FONTNAME", (0, 1), (-1, -1), font),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
        ])
    )
    elements.append(table)
    doc.build(elements)
    return buf.getvalue()
