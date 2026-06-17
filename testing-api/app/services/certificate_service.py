from datetime import datetime, timezone

from io import BytesIO

from pathlib import Path



from reportlab.lib import colors

from reportlab.lib.pagesizes import A4

from reportlab.lib.units import cm

from reportlab.pdfgen import canvas

from sqlalchemy.orm import Session, joinedload



from app.core.config import settings

from app.models import OrganizationSettings, TestSession

from app.services.pdf_fonts import ensure_pdf_fonts





def get_org_settings(db: Session) -> OrganizationSettings:

    org = db.query(OrganizationSettings).first()

    if org is None:

        org = OrganizationSettings(company_name="AuditTest")

        db.add(org)

        db.commit()

        db.refresh(org)

    return org





def generate_certificate_pdf(db: Session, session: TestSession) -> bytes:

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

    if session is None or session.result is None:

        raise ValueError("Сессия без результата")



    org = get_org_settings(db)

    font, font_bold = ensure_pdf_fonts()



    buffer = BytesIO()

    c = canvas.Canvas(buffer, pagesize=A4)

    width, height = A4



    if org.logo_path:

        logo = Path(org.logo_path)

        if logo.is_file():

            c.drawImage(str(logo), width / 2 - 2 * cm, height - 5 * cm, width=4 * cm, preserveAspectRatio=True)



    c.setFillColor(colors.HexColor("#1e3a5f"))

    c.setFont(font_bold, 28)

    c.drawCentredString(width / 2, height - 7 * cm, "СЕРТИФИКАТ")



    c.setFillColor(colors.black)

    c.setFont(font, 14)

    c.drawCentredString(width / 2, height - 8.5 * cm, "Подтверждает успешную сдачу теста")



    c.setFont(font_bold, 18)

    c.drawCentredString(width / 2, height - 10 * cm, session.employee.fio)



    c.setFont(font, 14)

    c.drawCentredString(width / 2, height - 11.5 * cm, f"«{session.test.title}»")



    score = session.result.score

    passed_text = "Сдан" if session.result.passed else "Не сдан"

    c.drawCentredString(width / 2, height - 13 * cm, f"Результат: {score}% — {passed_text}")



    finished = session.finished_at or datetime.now(timezone.utc)

    c.setFont(font, 11)

    c.setFillColor(colors.grey)

    c.drawCentredString(width / 2, height - 14.5 * cm, finished.strftime("%d.%m.%Y"))



    c.setFillColor(colors.HexColor("#64748b"))

    c.drawCentredString(width / 2, 3 * cm, org.company_name)



    if org.signature_path:

        sig = Path(org.signature_path)

        if sig.is_file():

            c.drawImage(str(sig), width / 2 - 3 * cm, 4 * cm, width=6 * cm, height=2 * cm, preserveAspectRatio=True)



    c.showPage()

    c.save()

    return buffer.getvalue()

