SESSION_STATUS_LABELS: dict[str, str] = {
    "created": "Создана",
    "in_progress": "В процессе",
    "pending_review": "На проверке",
    "finished": "Завершена",
}

QUESTION_TYPE_LABELS: dict[str, str] = {
    "single_choice": "Выбор варианта",
    "multi_choice": "Несколько вариантов",
    "text_input": "Свободный ответ",
    "file_upload": "Загрузка файла",
}


def session_status_label(status: str) -> str:
    return SESSION_STATUS_LABELS.get(status, status)


def question_type_label(qtype: str) -> str:
    return QUESTION_TYPE_LABELS.get(qtype, qtype)
