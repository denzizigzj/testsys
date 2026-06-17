from telegram import InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup

from bot.states import (
    SECTION_ADMIN,
    SECTION_DOCUMENTS,
    SECTION_EMPLOYEES,
    SECTION_REPORTS,
    SECTION_TESTS,
)

BTN_EMPLOYEES = "1. Сотрудники"
BTN_TESTS = "2. Аттестации и тесты"
BTN_DOCUMENTS = "3. Кадровые документы"
BTN_REPORTS = "4. Отчёты"
BTN_ADMIN = "5. Администрирование"
BTN_MENU = "↩ Главное меню"
BTN_EXPORT = "📤 Экспорт результатов"
BTN_ASSIGN = "📋 Назначить аттестацию"


def main_menu_keyboard(show_admin: bool = False) -> ReplyKeyboardMarkup:
    rows = [
        [KeyboardButton(BTN_EMPLOYEES)],
        [KeyboardButton(BTN_TESTS)],
        [KeyboardButton(BTN_DOCUMENTS), KeyboardButton(BTN_REPORTS)],
    ]
    if show_admin:
        rows.append([KeyboardButton(BTN_ADMIN)])
    rows.append([KeyboardButton(BTN_MENU)])
    return ReplyKeyboardMarkup(
        keyboard=rows,
        resize_keyboard=True,
        input_field_placeholder="Раздел 1С — выберите пункт меню",
    )


def admin_menu_keyboard(can_assign: bool = False, can_export: bool = False) -> ReplyKeyboardMarkup:
    rows: list[list[KeyboardButton]] = []
    if can_assign:
        rows.append([KeyboardButton(BTN_ASSIGN)])
    if can_export:
        rows.append([KeyboardButton(BTN_EXPORT)])
    rows.append([KeyboardButton(BTN_MENU)])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


def assigned_tests_keyboard(items: list[dict]) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for item in items:
        sid = item["session_id"]
        title = item["test_title"][:40]
        if item.get("can_resume"):
            label = f"▶ Продолжить: {title}"
        else:
            label = f"▶ Начать: {title}"
        rows.append([InlineKeyboardButton(label, callback_data=f"resume:{sid}")])
    return InlineKeyboardMarkup(rows)


def history_keyboard(history: list[dict]) -> InlineKeyboardMarkup | None:
    rows: list[list[InlineKeyboardButton]] = []
    for item in history:
        sid = item["session_id"]
        if item["status"] == "finished":
            rows.append(
                [
                    InlineKeyboardButton(
                        f"📄 Результат #{sid}",
                        callback_data=f"result:{sid}",
                    )
                ]
            )
        else:
            rows.append(
                [
                    InlineKeyboardButton(
                        f"🔍 Статус #{sid}",
                        callback_data=f"status:{sid}",
                    )
                ]
            )
    return InlineKeyboardMarkup(rows) if rows else None


def documents_keyboard(sessions: list[dict]) -> InlineKeyboardMarkup | None:
    rows: list[list[InlineKeyboardButton]] = []
    for item in sessions:
        sid = item["session_id"]
        title = item["test_title"][:25]
        row = [
            InlineKeyboardButton(f"📜 Сертификат #{sid}", callback_data=f"cert:{sid}"),
            InlineKeyboardButton(f"📋 Протокол #{sid}", callback_data=f"proto:{sid}"),
        ]
        rows.append(row)
        rows.append([InlineKeyboardButton(f"📄 {title}", callback_data=f"result:{sid}")])
    return InlineKeyboardMarkup(rows) if rows else None


def assign_tests_keyboard(tests: list[dict]) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(f"📝 {t['title'][:35]}", callback_data=f"assign:{t['id']}")]
        for t in tests[:15]
    ]
    return InlineKeyboardMarkup(rows)


def test_link_keyboard(test_url: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[InlineKeyboardButton("▶️ Открыть форму теста", url=test_url)]])


def free_tests_keyboard(tests: list[dict]) -> InlineKeyboardMarkup | None:
    rows = [
        [InlineKeyboardButton(f"▶ {test['title'][:35]}", callback_data=f"start:{test['id']}")]
        for test in tests[:10]
    ]
    return InlineKeyboardMarkup(rows) if rows else None


SECTION_BUTTONS = {
    BTN_EMPLOYEES: SECTION_EMPLOYEES,
    BTN_TESTS: SECTION_TESTS,
    BTN_DOCUMENTS: SECTION_DOCUMENTS,
    BTN_REPORTS: SECTION_REPORTS,
    BTN_ADMIN: SECTION_ADMIN,
}
