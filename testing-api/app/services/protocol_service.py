from datetime import datetime, timezone
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.pdfgen import canvas
from sqlalchemy.orm import Session, joinedload

from app.models import SessionStatus, TestSession
from app.services.certificate_service import get_org_settings
from app.services.pdf_fonts import ensure_pdf_fonts


def generate_protocol_pdf(db: Session, session: TestSession) -> bytes:
    session = (
        db.query(TestSession)
        .options(
            joinedload(TestSession.employee),
            joinedload(TestSession.test),
            joinedload(TestSession.result),
        )
        .filter(TestSession.id == session.id)
        .first()
    )
    if session is None or session.result is None or session.status != SessionStatus.FINISHED:
        raise ValueError("Протокол доступен только для завершённых сессий")

    org = get_org_settings(db)
    font, font_bold = ensure_pdf_fonts()

    buffer = BytesIO()
    c = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4

    c.setFillColor(colors.HexColor("#333333"))
    c.setFont(font_bold, 16)
    c.drawCentredString(width / 2, height - 2.5 * cm, org.company_name)

    c.setFont(font_bold, 14)
    c.drawCentredString(width / 2, height - 4 * cm, "ПРОТОКОЛ АТТЕСТАЦИИ")

    c.setFont(font, 11)
    y = height - 6 * cm
    finished = session.finished_at or datetime.now(timezone.utc)
    lines = [
        f"№ {session.id} от {finished.strftime('%d.%m.%Y')}",
        "",
        f"Сотрудник: {session.employee.fio}",
        f"Подразделение: {session.employee.department or '—'}",
        f"Тест: «{session.test.title}»",
        f"Результат: {session.result.score}% — {'Сдан' if session.result.passed else 'Не сдан'}",
    ]
    if session.deadline_at:
        lines.append(f"Срок сдачи: {session.deadline_at.strftime('%d.%m.%Y %H:%M')}")

    for line in lines:
        c.drawString(2 * cm, y, line)
        y -= 0.7 * cm

    c.setFont(font, 9)
    c.setFillColor(colors.grey)
    c.drawString(2 * cm, 3 * cm, "Документ сформирован автоматически системой AuditTest (режим 1С)")

    c.showPage()
    c.save()
    return buffer.getvalue()
