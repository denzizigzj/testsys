"""Тексты интерфейса в стиле 1С."""

HEADER_1C = (
    "📋 <b>1С: Зарплата и управление персоналом</b>\n"
    "<i>Эмулятор AuditTest — раздел «{section}»</i>\n"
)


def menu_hint(role_label: str) -> str:
    return (
        f"Пользователь: <b>{role_label}</b>\n"
        "Выберите раздел кнопкой или командой /menu.\n"
        "Команды: /employees · /my_tests · /reports"
    )
