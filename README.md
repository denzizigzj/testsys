# TestSys

Онлайн-платформа для тестирования: регистрация и вход по ролям (учитель / студент), создание тестов, прохождение, отчёты и автогенерация вопросов через LLM.

| | |
|---|---|
| **API** | http://localhost:8000 |
| **Приложение** | http://localhost:3000 |

## Возможности

- JWT-аутентификация (access в памяти, refresh в HttpOnly cookie)
- Кабинет учителя: черновики, публикация, ручные и LLM-вопросы, отчёты
- Кабинет студента: доступные тесты, попытки, результаты
- Интеграция с OpenAI или локальной Ollama

## Стек

**Backend** — Django 4.2, DRF, PostgreSQL, SimpleJWT  
**Frontend** — React 18, React Router, Axios  
**Инфра** — Docker Compose

## Быстрый старт

**Нужно:** Docker и Docker Compose

```bash
cd backend
cp .env.example .env
# отредактируйте backend/.env
cd ..
docker compose up --build
```

Создать администратора:

```bash
docker compose exec backend python manage.py createsuperuser
```

### Ollama (опционально)

В `backend/.env`:

```env
LLM_API_URL=http://host.docker.internal:11434/v1/chat/completions
LLM_MODEL=llama3.2:1b
LLM_NO_AUTH=true
```

На хосте: `ollama pull llama3.2:1b`

## Локально без Docker

<details>
<summary>Backend</summary>

```bash
cd backend
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # Linux / macOS
pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py runserver 0.0.0.0:8000
```

</details>

<details>
<summary>Frontend</summary>

```bash
cd frontend
npm install
npm start
```

При необходимости: `REACT_APP_API_URL=http://localhost:8000/api` в `frontend/.env`.

</details>

## API

Базовый путь: `/api`

| Метод | Путь | Описание |
|-------|------|----------|
| POST | `/auth/register/` | Регистрация |
| POST | `/auth/login/` | Вход |
| POST | `/auth/logout/` | Выход |
| POST | `/auth/token/refresh/` | Обновление access |
| GET | `/auth/me/` | Текущий пользователь |
| POST | `/question-generator/generate/` | Генерация вопросов (LLM) |
| * | `/testengine/...` | Тесты, черновики, попытки |

## Структура

```
pi/
├── backend/     # Django API
├── frontend/    # React UI
└── docker-compose.yml
```

Секреты храните только в `backend/.env` (в репозиторий не коммитить).
