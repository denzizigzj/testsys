import logging
import smtplib
from datetime import datetime, timedelta, timezone
from email.mime.text import MIMEText

import httpx
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.models import SessionStatus, TestSession

logger = logging.getLogger(__name__)


def _format_deadline(deadline: datetime) -> str:
    if deadline.tzinfo is None:
        deadline = deadline.replace(tzinfo=timezone.utc)
    return deadline.strftime("%d.%m.%Y %H:%M")


def _1c_header() -> str:
    return "📋 <b>1С: Зарплата и управление персоналом</b> (эмулятор AuditTest)\n"


def _session_block(session: TestSession, test_url: str) -> str:
    deadline_line = ""
    if session.deadline_at:
        deadline_line = f"Срок сдачи: <b>{_format_deadline(session.deadline_at)}</b>\n"
    return (
        f"Документ: <b>Назначение аттестации</b>\n"
        f"Сотрудник: {session.employee.fio}\n"
        f"Тест: «{session.test.title}»\n"
        f"{deadline_line}"
        f"Форма прохождения: {test_url}"
    )


def send_email(to: str, subject: str, body: str) -> bool:
    if not settings.SMTP_HOST or not to:
        return False
    msg = MIMEText(body, "plain", "utf-8")
    msg["Subject"] = subject
    msg["From"] = settings.SMTP_FROM
    msg["To"] = to
    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as server:
            if settings.SMTP_USE_TLS:
                server.starttls()
            if settings.SMTP_USER:
                server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.send_message(msg)
        return True
    except Exception:
        logger.exception("Failed to send email to %s", to)
        return False


def send_telegram(telegram_id: int, text: str) -> bool:
    if not settings.TELEGRAM_BOT_TOKEN or telegram_id <= 0:
        return False
    url = f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage"
    try:
        resp = httpx.post(url, json={"chat_id": telegram_id, "text": text, "parse_mode": "HTML"}, timeout=15)
        return resp.status_code == 200
    except Exception:
        logger.exception("Failed to send Telegram to %s", telegram_id)
        return False


def _notify_session(session: TestSession, message: str) -> None:
    send_telegram(session.employee.telegram_id, message)
    email = getattr(session.employee, "email", None)
    if email:
        plain = message.replace("<b>", "").replace("</b>", "").replace("«", "").replace("»", "")
        send_email(email, "1С ЗУП — напоминание об аттестации", plain)


def process_reminders(db: Session) -> int:
    if not settings.REMINDER_ENABLED:
        return 0

    now = datetime.now(timezone.utc)
    active_statuses = (SessionStatus.CREATED, SessionStatus.IN_PROGRESS)
    sessions = (
        db.query(TestSession)
        .options(joinedload(TestSession.employee), joinedload(TestSession.test))
        .filter(TestSession.status.in_(active_statuses), TestSession.deadline_at.isnot(None))
        .all()
    )

    sent = 0
    for session in sessions:
        deadline = session.deadline_at
        if deadline.tzinfo is None:
            deadline = deadline.replace(tzinfo=timezone.utc)

        test_url = f"{settings.BASE_URL}/test/{session.access_token}"
        block = _session_block(session, test_url)

        if now > deadline and not session.reminder_overdue_sent:
            _notify_session(
                session,
                _1c_header()
                + "⚠️ <b>Контроль сроков:</b> аттестация не сдана в установленный срок.\n\n"
                + block,
            )
            session.reminder_overdue_sent = True
            sent += 1
        elif not session.reminder_1d_sent and deadline - now <= timedelta(days=1) and deadline > now:
            _notify_session(
                session,
                _1c_header()
                + f"⏰ <b>Напоминание:</b> до окончания срока аттестации остался 1 день "
                f"({ _format_deadline(deadline) }).\n\n"
                + block,
            )
            session.reminder_1d_sent = True
            sent += 1
        elif not session.reminder_3d_sent and deadline - now <= timedelta(days=3) and deadline > now:
            _notify_session(
                session,
                _1c_header()
                + f"📅 <b>Планирование:</b> срок сдачи аттестации через 3 дня "
                f"({ _format_deadline(deadline) }).\n\n"
                + block,
            )
            session.reminder_3d_sent = True
            sent += 1

    if sent:
        db.commit()
    return sent
