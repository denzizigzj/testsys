import logging
from datetime import datetime
from io import BytesIO

import httpx
from telegram import Update
from telegram.error import BadRequest
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from app.core.labels import session_status_label
from bot.api_client import api_client
from bot.config import settings
from bot.keyboards import (
    BTN_ADMIN,
    BTN_ASSIGN,
    BTN_DOCUMENTS,
    BTN_EMPLOYEES,
    BTN_EXPORT,
    BTN_MENU,
    BTN_REPORTS,
    BTN_TESTS,
    SECTION_BUTTONS,
    admin_menu_keyboard,
    assign_tests_keyboard,
    assigned_tests_keyboard,
    documents_keyboard,
    free_tests_keyboard,
    history_keyboard,
    main_menu_keyboard,
    test_link_keyboard,
)
from bot.messages import HEADER_1C, menu_hint
from bot.states import (
    SECTION_ADMIN,
    SECTION_DOCUMENTS,
    SECTION_EMPLOYEES,
    SECTION_LABELS,
    SECTION_MAIN,
    SECTION_REPORTS,
    SECTION_TESTS,
)

logger = logging.getLogger(__name__)

ASSIGN_WAIT_EMPLOYEE = "assign_wait_employee"


def _format_dt(value: str | None) -> str:
    if not value:
        return "—"
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return dt.strftime("%d.%m.%Y %H:%M")
    except ValueError:
        return value


async def _api_unavailable_message(exc: Exception) -> str:
    healthy = await api_client.health_check()
    if not healthy:
        return (
            "❌ <b>Ошибка связи с сервером 1С</b>\n\n"
            "Платформа тестирования недоступна. Запустите:\n"
            "<code>docker compose up --build</code>\n\n"
            f"API: <code>{settings.API_BASE_URL}</code>"
        )
    return f"❌ Ошибка: {exc}"


async def _load_profile(update: Update) -> dict | None:
    user = update.effective_user
    if not user:
        return None
    fio = " ".join(filter(None, [user.first_name, user.last_name]))
    try:
        return await api_client.get_profile(user.id, fio=fio or None)
    except httpx.HTTPError as exc:
        logger.exception("Failed to load profile")
        text = await _api_unavailable_message(exc)
        await update.effective_message.reply_text(text, parse_mode="HTML")
        return None


def _show_admin(profile: dict) -> bool:
    perms = profile.get("permissions") or {}
    return any(
        [
            perms.get("view_employees"),
            perms.get("assign_tests"),
            perms.get("export_results"),
        ]
    )


async def _set_section(telegram_id: int, section: str) -> None:
    try:
        await api_client.set_state(telegram_id, section)
    except httpx.HTTPError:
        logger.exception("Failed to save bot section")


async def _send_main_menu(update: Update, profile: dict) -> None:
    section_label = SECTION_LABELS[SECTION_MAIN]
    text = HEADER_1C.format(section=section_label) + menu_hint(profile.get("role_label", "Сотрудник"))
    await update.effective_message.reply_text(
        text,
        parse_mode="HTML",
        reply_markup=main_menu_keyboard(show_admin=_show_admin(profile)),
    )


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    profile = await _load_profile(update)
    if profile is None:
        return
    await _set_section(update.effective_user.id, SECTION_MAIN)
    await _send_main_menu(update, profile)


async def menu_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await start_command(update, context)


async def employees_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _section_employees(update, context)


async def my_tests_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _section_tests(update, context)


async def reports_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _section_reports(update, context)


async def _section_employees(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    profile = await _load_profile(update)
    if profile is None:
        return
    telegram_id = update.effective_user.id
    await _set_section(telegram_id, SECTION_EMPLOYEES)

    perms = profile.get("permissions") or {}
    if not perms.get("view_employees"):
        text = (
            HEADER_1C.format(section=SECTION_LABELS[SECTION_EMPLOYEES])
            + f"<b>{profile['fio']}</b>\n"
            f"Telegram ID: <code>{telegram_id}</code>\n"
            f"Подразделение: {profile.get('department_name') or '—'}\n"
            f"Роль: {profile.get('role_label')}"
        )
        await update.effective_message.reply_text(
            text,
            parse_mode="HTML",
            reply_markup=main_menu_keyboard(show_admin=_show_admin(profile)),
        )
        return

    try:
        employees = await api_client.list_employees(telegram_id)
    except httpx.HTTPStatusError as exc:
        await update.effective_message.reply_text(
            f"❌ {exc.response.text}",
            reply_markup=main_menu_keyboard(show_admin=_show_admin(profile)),
        )
        return
    except httpx.HTTPError as exc:
        await update.effective_message.reply_text(await _api_unavailable_message(exc), parse_mode="HTML")
        return

    if not employees:
        await update.effective_message.reply_text(
            HEADER_1C.format(section=SECTION_LABELS[SECTION_EMPLOYEES]) + "Справочник пуст.",
            parse_mode="HTML",
            reply_markup=main_menu_keyboard(show_admin=_show_admin(profile)),
        )
        return

    lines = [HEADER_1C.format(section=SECTION_LABELS[SECTION_EMPLOYEES]), "<b>Справочник «Сотрудники»</b>\n"]
    for emp in employees[:25]:
        rate = f"{emp['pass_rate']}%" if emp.get("pass_rate") is not None else "—"
        lines.append(
            f"• <b>{emp['fio']}</b>\n"
            f"  Отдел: {emp.get('department') or '—'} | TG: <code>{emp['telegram_id']}</code>\n"
            f"  Активных: {emp.get('active_sessions', 0)} | Сдано: {rate}\n"
        )
    if len(employees) > 25:
        lines.append(f"\n… ещё {len(employees) - 25} записей (см. веб-панель)")

    await update.effective_message.reply_text(
        "\n".join(lines),
        parse_mode="HTML",
        reply_markup=main_menu_keyboard(show_admin=_show_admin(profile)),
    )


async def _section_tests(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    profile = await _load_profile(update)
    if profile is None:
        return
    telegram_id = update.effective_user.id
    await _set_section(telegram_id, SECTION_TESTS)

    try:
        assigned = await api_client.list_assigned_tests(telegram_id)
    except httpx.HTTPError as exc:
        await update.effective_message.reply_text(await _api_unavailable_message(exc), parse_mode="HTML")
        return

    lines = [
        HEADER_1C.format(section=SECTION_LABELS[SECTION_TESTS]),
        "<b>Журнал «Назначенные аттестации»</b>\n",
    ]

    if assigned:
        for item in assigned:
            status = session_status_label(item["status"])
            deadline = _format_dt(item.get("deadline_at"))
            action = "Продолжить" if item.get("can_resume") else "Начать"
            lines.append(
                f"• <b>{item['test_title']}</b> (#{item['session_id']})\n"
                f"  Статус: {status} | Срок: {deadline}\n"
                f"  Действие: {action}\n"
            )
        markup = assigned_tests_keyboard(assigned)
        lines.append("\n👇 Выберите тест для прохождения:")
    else:
        lines.append("Нет активных назначений.\nМожно начать свободный тест из каталога:")
        try:
            tests = await api_client.list_tests()
        except httpx.HTTPError:
            tests = []
        markup = free_tests_keyboard(tests)
        if not tests:
            lines.append("Каталог тестов пуст.")

    await update.effective_message.reply_text(
        "\n".join(lines),
        parse_mode="HTML",
        reply_markup=markup or main_menu_keyboard(show_admin=_show_admin(profile)),
    )


async def _section_documents(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    profile = await _load_profile(update)
    if profile is None:
        return
    telegram_id = update.effective_user.id
    await _set_section(telegram_id, SECTION_DOCUMENTS)

    try:
        history = await api_client.get_employee_history(telegram_id)
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 404:
            history = []
        else:
            await update.effective_message.reply_text(f"❌ {exc.response.text}")
            return
    except httpx.HTTPError as exc:
        await update.effective_message.reply_text(await _api_unavailable_message(exc), parse_mode="HTML")
        return

    finished = [h for h in history if h.get("status") == "finished"]
    lines = [
        HEADER_1C.format(section=SECTION_LABELS[SECTION_DOCUMENTS]),
        "<b>Кадровые документы</b>\n",
        "Печатные формы: сертификат, протокол аттестации.\n",
    ]

    if not finished:
        lines.append("Завершённых аттестаций пока нет.")
        markup = None
    else:
        for item in finished[:10]:
            score = f"{item['score']}%" if item.get("score") is not None else "—"
            passed = "✅" if item.get("passed") else "❌"
            lines.append(f"• {item['test_title']} — {score} {passed}")
        doc_items = [
            {"session_id": h["session_id"], "test_title": h["test_title"]} for h in finished[:10]
        ]
        markup = documents_keyboard(doc_items)
        lines.append("\n👇 Скачать PDF:")

    await update.effective_message.reply_text(
        "\n".join(lines),
        parse_mode="HTML",
        reply_markup=markup or main_menu_keyboard(show_admin=_show_admin(profile)),
    )


async def _section_reports(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    profile = await _load_profile(update)
    if profile is None:
        return
    telegram_id = update.effective_user.id
    await _set_section(telegram_id, SECTION_REPORTS)

    try:
        report = await api_client.get_report(telegram_id)
    except httpx.HTTPError as exc:
        await update.effective_message.reply_text(await _api_unavailable_message(exc), parse_mode="HTML")
        return

    dept = report.get("department_name")
    scope = f"Подразделение: <b>{dept}</b>\n" if dept else ""
    text = (
        HEADER_1C.format(section=SECTION_LABELS[SECTION_REPORTS])
        + "<b>Отчёт «Сводка по аттестациям»</b>\n\n"
        + scope
        + f"Сотрудников: <b>{report['total_employees']}</b>\n"
        + f"Активных назначений: <b>{report['active_sessions']}</b>\n"
        + f"Завершено: <b>{report['finished_sessions']}</b>\n"
        + f"Сдано: <b>{report['passed_count']}</b> | Не сдано: <b>{report['failed_count']}</b>\n"
        + f"% сдачи: <b>{report['pass_rate']}%</b>\n"
        + f"Просрочено: <b>{report['overdue_count']}</b>"
    )
    await update.effective_message.reply_text(
        text,
        parse_mode="HTML",
        reply_markup=main_menu_keyboard(show_admin=_show_admin(profile)),
    )


async def _section_admin(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    profile = await _load_profile(update)
    if profile is None:
        return
    perms = profile.get("permissions") or {}
    if not _show_admin(profile):
        await update.effective_message.reply_text(
            "Раздел «Администрирование» доступен HR и руководителям.",
            reply_markup=main_menu_keyboard(show_admin=False),
        )
        return

    await _set_section(update.effective_user.id, SECTION_ADMIN)
    lines = [
        HEADER_1C.format(section=SECTION_LABELS[SECTION_ADMIN]),
        "<b>Администрирование</b>\n",
    ]
    if perms.get("assign_tests"):
        lines.append("• Назначить аттестацию сотруднику")
    if perms.get("export_results"):
        lines.append("• Экспорт результатов (Excel)")
    await update.effective_message.reply_text(
        "\n".join(lines),
        parse_mode="HTML",
        reply_markup=admin_menu_keyboard(
            can_assign=bool(perms.get("assign_tests")),
            can_export=bool(perms.get("export_results")),
        ),
    )


async def text_router(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text = (update.message.text or "").strip()

    if context.user_data.get("awaiting") == ASSIGN_WAIT_EMPLOYEE:
        await assign_employee_id_handler(update, context)
        return

    if text == BTN_MENU:
        await start_command(update, context)
        return

    if text in SECTION_BUTTONS:
        section = SECTION_BUTTONS[text]
        if section == SECTION_EMPLOYEES:
            await _section_employees(update, context)
        elif section == SECTION_TESTS:
            await _section_tests(update, context)
        elif section == SECTION_DOCUMENTS:
            await _section_documents(update, context)
        elif section == SECTION_REPORTS:
            await _section_reports(update, context)
        elif section == SECTION_ADMIN:
            await _section_admin(update, context)
        return

    if text == BTN_EXPORT:
        await export_handler(update, context)
        return

    if text == BTN_ASSIGN:
        await assign_start_handler(update, context)
        return


async def export_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    profile = await _load_profile(update)
    if profile is None:
        return
    perms = profile.get("permissions") or {}
    if not perms.get("export_results"):
        await update.message.reply_text("❌ Нет прав на экспорт.")
        return

    try:
        data, filename, _media = await api_client.download_export(update.effective_user.id, "xlsx")
    except httpx.HTTPStatusError as exc:
        await update.message.reply_text(f"❌ {exc.response.text}")
        return
    except httpx.HTTPError as exc:
        await update.message.reply_text(await _api_unavailable_message(exc), parse_mode="HTML")
        return

    await update.message.reply_document(
        document=BytesIO(data),
        filename=filename,
        caption="📤 <b>Экспорт результатов</b> (формат 1С-отчёт)",
        parse_mode="HTML",
    )


async def assign_start_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    profile = await _load_profile(update)
    if profile is None:
        return
    if not (profile.get("permissions") or {}).get("assign_tests"):
        await update.message.reply_text("❌ Нет прав на назначение.")
        return

    try:
        tests = await api_client.list_tests_for_assign()
    except httpx.HTTPError as exc:
        await update.message.reply_text(await _api_unavailable_message(exc), parse_mode="HTML")
        return

    if not tests:
        await update.message.reply_text("Нет доступных тестов.")
        return

    await update.message.reply_text(
        HEADER_1C.format(section="Назначение аттестации")
        + "Выберите тест, затем введите Telegram ID сотрудника:",
        parse_mode="HTML",
        reply_markup=assign_tests_keyboard(tests),
    )


async def assign_employee_id_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    test_id = context.user_data.get("assign_test_id")
    if not test_id:
        context.user_data.pop("awaiting", None)
        return

    try:
        employee_tid = int(update.message.text.strip())
    except ValueError:
        await update.message.reply_text("Введите числовой Telegram ID (узнать: @userinfobot)")
        return

    context.user_data.pop("awaiting", None)
    context.user_data.pop("assign_test_id", None)

    try:
        result = await api_client.assign_test(
            manager_telegram_id=update.effective_user.id,
            employee_telegram_id=employee_tid,
            test_id=test_id,
        )
    except httpx.HTTPStatusError as exc:
        await update.message.reply_text(f"❌ {exc.response.text}")
        return
    except httpx.HTTPError as exc:
        await update.message.reply_text(await _api_unavailable_message(exc), parse_mode="HTML")
        return

    await update.message.reply_text(
        "✅ <b>Документ «Назначение аттестации» проведён</b>\n\n"
        f"Сотрудник TG: <code>{employee_tid}</code>\n"
        f"Сессия создана. Ссылка:\n<code>{result.get('test_url', '')}</code>",
        parse_mode="HTML",
        reply_markup=main_menu_keyboard(show_admin=True),
    )


async def on_resume_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    session_id = int(query.data.split(":")[1])
    telegram_id = update.effective_user.id

    try:
        assigned = await api_client.list_assigned_tests(telegram_id)
        item = next((a for a in assigned if a["session_id"] == session_id), None)
        if item is None:
            info = await api_client.get_session(session_id)
            test_url = info.get("test_url") or f"{settings.BASE_URL}/test/{info.get('access_token', '')}"
            can_resume = info.get("status") == "in_progress"
        else:
            test_url = item["test_url"]
            can_resume = item.get("can_resume", False)
    except httpx.HTTPError as exc:
        await query.message.reply_text(await _api_unavailable_message(exc), parse_mode="HTML")
        return

    label = "Продолжить" if can_resume else "Открыть"
    text = (
        f"📋 <b>{label} аттестацию</b>\n\n"
        f"Сессия #{session_id}\n"
        f"Ссылка на форму:\n<code>{test_url}</code>"
    )
    try:
        await query.message.reply_text(
            text,
            parse_mode="HTML",
            reply_markup=test_link_keyboard(test_url),
        )
    except BadRequest:
        await query.message.reply_text(text, parse_mode="HTML")


async def on_start_test_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    test_id = int(query.data.split(":")[1])
    telegram_id = update.effective_user.id

    try:
        assigned = await api_client.list_assigned_tests(telegram_id)
        existing = next(
            (a for a in assigned if a["test_id"] == test_id and a["status"] in ("created", "in_progress")),
            None,
        )
        if existing:
            test_url = existing["test_url"]
            session_id = existing["session_id"]
        else:
            session = await api_client.create_session(telegram_id, test_id)
            test_url = session.get("test_url") or f"{settings.BASE_URL}/test/{session.get('access_token', '')}"
            session_id = session["session_id"]
    except httpx.HTTPStatusError as exc:
        await query.message.reply_text(f"❌ {exc.response.text}")
        return
    except httpx.HTTPError as exc:
        await query.message.reply_text(await _api_unavailable_message(exc), parse_mode="HTML")
        return

    await query.message.reply_text(
        f"✅ Сессия <b>#{session_id}</b> создана.\n\n<code>{test_url}</code>",
        parse_mode="HTML",
        reply_markup=test_link_keyboard(test_url),
    )


async def on_assign_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    test_id = int(query.data.split(":")[1])
    context.user_data["assign_test_id"] = test_id
    context.user_data["awaiting"] = ASSIGN_WAIT_EMPLOYEE
    await query.message.reply_text(
        "Введите <b>Telegram ID</b> сотрудника для назначения аттестации:",
        parse_mode="HTML",
    )


async def on_status_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    session_id = int(query.data.split(":")[1])
    try:
        info = await api_client.get_session(session_id)
    except httpx.HTTPError as exc:
        await query.message.reply_text(await _api_unavailable_message(exc), parse_mode="HTML")
        return

    await query.message.reply_text(
        f"📌 Сессия #{info['session_id']}\n"
        f"Тест: {info['test_title']}\n"
        f"Статус: {session_status_label(info['status'])}\n"
        f"Срок: {_format_dt(info.get('deadline_at'))}",
        parse_mode="HTML",
    )


async def on_result_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    session_id = int(query.data.split(":")[1])

    try:
        result = await api_client.get_session_result(session_id)
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 400:
            await query.message.reply_text("⏳ Тест на проверке или не завершён.")
            return
        await query.message.reply_text(f"❌ {exc.response.text}")
        return
    except httpx.HTTPError as exc:
        await query.message.reply_text(await _api_unavailable_message(exc), parse_mode="HTML")
        return

    status = "Сдан ✅" if result["passed"] else "Не сдан ❌"
    lines = [
        f"<b>Результат сессии #{session_id}</b>\n",
        f"Балл: <b>{result['score']}%</b>",
        f"Итог: <b>{status}</b>\n",
    ]
    wrong = [a for a in result.get("answers", []) if a.get("is_correct") is False]
    if wrong:
        lines.append("<b>Ошибки:</b>")
        for a in wrong[:5]:
            q = a.get("question_text", "")[:60]
            lines.append(f"• {q}…")
    await query.message.reply_text("\n".join(lines), parse_mode="HTML")


async def on_cert_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    session_id = int(query.data.split(":")[1])
    telegram_id = update.effective_user.id
    try:
        pdf = await api_client.download_certificate(telegram_id, session_id)
    except httpx.HTTPStatusError as exc:
        await query.message.reply_text(f"❌ {exc.response.text}")
        return
    except httpx.HTTPError as exc:
        await query.message.reply_text(await _api_unavailable_message(exc), parse_mode="HTML")
        return

    await query.message.reply_document(
        document=BytesIO(pdf),
        filename=f"certificate_{session_id}.pdf",
        caption=f"📜 Сертификат — сессия #{session_id}",
    )


async def on_proto_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    session_id = int(query.data.split(":")[1])
    telegram_id = update.effective_user.id
    try:
        pdf = await api_client.download_protocol(telegram_id, session_id)
    except httpx.HTTPStatusError as exc:
        await query.message.reply_text(f"❌ {exc.response.text}")
        return
    except httpx.HTTPError as exc:
        await query.message.reply_text(await _api_unavailable_message(exc), parse_mode="HTML")
        return

    await query.message.reply_document(
        document=BytesIO(pdf),
        filename=f"protocol_{session_id}.pdf",
        caption=f"📋 Протокол аттестации — сессия #{session_id}",
    )


def build_application() -> Application:
    if not settings.TELEGRAM_BOT_TOKEN or settings.TELEGRAM_BOT_TOKEN == "YOUR_BOT_TOKEN_HERE":
        raise SystemExit(
            "TELEGRAM_BOT_TOKEN не задан.\n"
            "Получите токен у @BotFather и добавьте в testing-api/.env"
        )

    builder = (
        Application.builder()
        .token(settings.TELEGRAM_BOT_TOKEN)
        .connect_timeout(30.0)
        .read_timeout(30.0)
        .write_timeout(30.0)
        .pool_timeout(30.0)
        .get_updates_connect_timeout(30.0)
        .get_updates_read_timeout(30.0)
        .get_updates_write_timeout(30.0)
        .get_updates_pool_timeout(30.0)
    )
    if settings.TELEGRAM_PROXY_URL:
        builder = builder.proxy(settings.TELEGRAM_PROXY_URL).get_updates_proxy(
            settings.TELEGRAM_PROXY_URL
        )
    app = builder.build()

    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("menu", menu_command))
    app.add_handler(CommandHandler("employees", employees_command))
    app.add_handler(CommandHandler("my_tests", my_tests_command))
    app.add_handler(CommandHandler("reports", reports_command))
    app.add_handler(CommandHandler("otchety", reports_command))

    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_router))

    app.add_handler(CallbackQueryHandler(on_resume_callback, pattern=r"^resume:\d+$"))
    app.add_handler(CallbackQueryHandler(on_start_test_callback, pattern=r"^start:\d+$"))
    app.add_handler(CallbackQueryHandler(on_assign_callback, pattern=r"^assign:\d+$"))
    app.add_handler(CallbackQueryHandler(on_status_callback, pattern=r"^status:\d+$"))
    app.add_handler(CallbackQueryHandler(on_result_callback, pattern=r"^result:\d+$"))
    app.add_handler(CallbackQueryHandler(on_cert_callback, pattern=r"^cert:\d+$"))
    app.add_handler(CallbackQueryHandler(on_proto_callback, pattern=r"^proto:\d+$"))

    return app
