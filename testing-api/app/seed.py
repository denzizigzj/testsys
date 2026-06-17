"""Seed database with demo data, org structure and admin users."""



from sqlalchemy.orm import Session



from app.core.config import settings

from app.db.session import SessionLocal

from app.models import AdminRole, AdminUser, AnswerOption, Department, JobRole, Question, QuestionType, Test

from app.services.rbac import hash_password



SEED_DEPARTMENTS = ["IT", "HR", "Продажи", "Бухгалтерия"]

SEED_ROLES = ["Junior", "Middle", "Senior", "QA Engineer", "Team Lead"]



SEED_TESTS: list[tuple[str, str, int, list[dict]]] = [

    (

        "Вводный тест для аудита",

        "Демонстрационный тест для проверки знаний. Подходит для любой организации.",

        30,

        [

            {

                "text": "Какой цвет знака безопасности обозначает запрещение?",

                "options": [("Красный", True), ("Зелёный", False), ("Синий", False), ("Жёлтый", False)],

            },

            {

                "text": "Что необходимо сделать при обнаружении пожара?",

                "options": [

                    ("Спрятаться", False),

                    ("Сообщить и эвакуироваться", True),

                    ("Продолжить работу", False),

                    ("Закрыть окна", False),

                ],

            },

            {

                "text": "Как часто необходимо проверять огнетушители?",

                "options": [

                    ("Раз в 5 лет", False),

                    ("Никогда", False),

                    ("Согласно регламенту предприятия", True),

                    ("Только при проверке", False),

                ],

            },

            {

                "text": "Какие СИЗ обязательны на рабочем месте?",

                "options": [

                    ("Только перчатки", False),

                    ("Согласно нормам для данного участка", True),

                    ("Любая одежда", False),

                    ("СИЗ не нужны", False),

                ],

            },

            {

                "text": "Что делать при травме на рабочем месте?",

                "options": [

                    ("Продолжить смену", False),

                    ("Оказать первую помощь и сообщить руководителю", True),

                    ("Уйти домой", False),

                    ("Ждать конца смены", False),

                ],

            },

        ],

    ),

    (

        "Аттестация Web-разработчика",

        "Проверка базовых знаний HTML, CSS, JavaScript, HTTP и современной frontend-разработки.",

        45,

        [

            {

                "text": "Какой HTML-тег используется для семантической основной части страницы?",

                "options": [("<main>", True), ("<div>", False), ("<section>", False), ("<article>", False)],

            },

            {

                "text": "Какое CSS-свойство включает flex-раскладку для контейнера?",

                "options": [

                    ("display: flex", True),

                    ("position: flex", False),

                    ("layout: flexbox", False),

                    ("flex: container", False),

                ],

            },

            {

                "text": "Что делает оператор === в JavaScript?",

                "options": [

                    ("Сравнивает значение и тип", True),

                    ("Только приводит типы", False),

                    ("Сравнивает только ссылки на объекты", False),

                    ("Присваивает значение", False),

                ],

            },

            {

                "text": "Какой HTTP-метод обычно используют для получения ресурса без изменения данных?",

                "options": [("GET", True), ("POST", False), ("PUT", False), ("DELETE", False)],

            },

            {

                "text": "Что такое CORS в контексте веб-приложений?",

                "options": [

                    ("Механизм контроля cross-origin запросов браузером", True),

                    ("Протокол шифрования CSS", False),

                    ("Фреймворк для React", False),

                    ("Формат сериализации JSON", False),

                ],

            },

        ],

    ),

]





def _add_test(db: Session, title: str, description: str, time_limit_minutes: int, questions_data: list[dict]) -> Test:

    test = Test(title=title, description=description, time_limit_minutes=time_limit_minutes)

    db.add(test)

    db.flush()



    for q_data in questions_data:

        q_type = QuestionType(q_data.get("type", "single_choice"))

        question = Question(

            test_id=test.id,

            text=q_data["text"],

            type=q_type,

            reference_answer=q_data.get("reference_answer"),

        )

        db.add(question)

        db.flush()

        if q_type in (QuestionType.TEXT_INPUT, QuestionType.FILE_UPLOAD):

            continue

        for text, is_correct in q_data.get("options", []):

            db.add(AnswerOption(question_id=question.id, text=text, is_correct=is_correct))



    return test





def seed_org(db: Session) -> None:

    for name in SEED_DEPARTMENTS:

        if not db.query(Department).filter(Department.name == name).first():

            db.add(Department(name=name))

    for name in SEED_ROLES:

        if not db.query(JobRole).filter(JobRole.name == name).first():

            db.add(JobRole(name=name))

    db.flush()



    admin = db.query(AdminUser).filter(AdminUser.username == settings.ADMIN_USERNAME).first()
    tg_id = settings.ADMIN_TELEGRAM_ID if settings.ADMIN_TELEGRAM_ID > 0 else None

    if admin is None:
        db.add(
            AdminUser(
                username=settings.ADMIN_USERNAME,
                password_hash=hash_password(settings.ADMIN_PASSWORD),
                role=AdminRole.ADMIN,
                telegram_id=tg_id,
            )
        )
        print(f"  + admin user «{settings.ADMIN_USERNAME}»")
    elif tg_id and admin.telegram_id != tg_id:
        admin.telegram_id = tg_id
        print(f"  ~ admin {settings.ADMIN_USERNAME} linked telegram_id={tg_id}")





def seed(db: Session) -> None:

    seed_org(db)

    created = 0

    for title, description, time_limit, questions in SEED_TESTS:

        if db.query(Test).filter(Test.title == title).first():

            continue

        test = _add_test(db, title, description, time_limit, questions)

        created += 1

        print(f"  + «{title}» — {len(questions)} вопросов (id={test.id})")



    db.commit()

    if created == 0:

        print("Seed: тесты уже есть.")

    else:

        print(f"Seed complete: добавлено тестов — {created}.")





def main() -> None:

    db = SessionLocal()

    try:

        seed(db)

    finally:

        db.close()





if __name__ == "__main__":

    main()

