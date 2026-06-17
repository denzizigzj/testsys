# AuditTest

**Платформа проверки знаний и аудита для любой организации.**  
Администратор создаёт тесты в веб-панели → назначает сотрудникам → сотрудники проходят через Telegram-бот или ссылку в браузере.

| | |
|---|---|
| **Панель администратора** | http://localhost:8001/admin |
| **API / Swagger** | http://localhost:8001/docs |
| **Логин админа** | `admin` / `admin123` (из `.env`) |

## Кто что делает

| Роль | Где работает | Действия |
|---|---|---|
| **Администратор** | Веб-панель `/admin` | Создаёт тесты, назначает аудит, смотрит результаты |
| **Сотрудник** | Telegram-бот | Получает тесты, проходит по ссылке, смотрит историю |
| **Интеграция** | REST API | Telegram-бот, 1С, корпоративный портал (в перспективе) |

## Стек

- Python 3.12, FastAPI, SQLAlchemy 2, Alembic
- PostgreSQL 15
- JWT (HS256, OAuth2 Client Credentials)
- Docker Compose

## Быстрый старт

```bash
cd testing-api
cp .env.example .env
docker compose up --build
```

При первом запуске автоматически:
1. Применяются миграции Alembic
2. Заполняется демо-тест (5 вопросов)
3. Стартует API на порту **8001**

PostgreSQL доступен на порту **5433** (чтобы не конфликтовать с основным проектом на 5432).

## Панель администратора (создание тестов)

**http://localhost:8001/admin** — здесь создаются тесты и назначаются сотрудникам.

1. Войдите: логин/пароль из `.env` (`ADMIN_USERNAME`, `ADMIN_PASSWORD`)
2. **Создать тест** — название, описание, вопросы с вариантами (● = правильный)
3. **Назначить аудит** — Telegram ID сотрудника + тест → получите ссылку
4. **Сессии / Сотрудники** — мониторинг результатов

Сотрудник может также сам начать тест в Telegram-боте (кнопка «Доступные тесты»).

## Telegram-бот

Бот — клиент API: выдаёт список тестов, создаёт сессию и отправляет ссылку на прохождение.

### Настройка

1. Создайте бота у [@BotFather](https://t.me/BotFather) и скопируйте токен.
2. В `testing-api/.env` замените placeholder:

```env
TELEGRAM_BOT_TOKEN=123456789:AAHxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
API_BASE_URL=http://localhost:8001
```

### Запуск бота (локально)

```bash
cd testing-api
# API должен быть запущен (docker compose up или uvicorn)
pip install -r requirements.txt
python -m bot
```

### Запуск бота (Docker)

```bash
cd testing-api
docker compose --profile bot up --build
```

### Команды бота

| Команда | Описание |
|---|---|
| `/start`, `/help` | Справка |
| `/tests` | Список тестов + кнопка «Начать» |
| `/history` | История прохождений |
| `/status <id>` | Статус сессии |
| `/result <id>` | Результат (после завершения теста) |

После `/tests` → «Начать» бот пришлёт ссылку вида `http://localhost:8001/test/<access_token>`.

## Локальная разработка (без Docker)

```bash
cd testing-api
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt
cp .env.example .env
# поднять PostgreSQL и применить миграции:
alembic upgrade head
python -m app.seed
uvicorn app.main:app --reload --port 8001
```

## Тесты

```bash
cd testing-api
pip install -r requirements.txt
pytest -v
```

## Переменные окружения

| Переменная | Описание |
|---|---|
| `DATABASE_URL` | Строка подключения PostgreSQL |
| `JWT_SECRET` | Секрет для подписи JWT |
| `JWT_CLIENT_ID` | client_id для OAuth2 Client Credentials |
| `JWT_CLIENT_SECRET` | client_secret для OAuth2 Client Credentials |
| `BASE_URL` | Публичный адрес сервера — попадает в ссылки на тесты и сертификаты (см. ниже) |

## Доступ с других устройств

`http://localhost:8001` работает **только на вашем компьютере**. Чтобы сотрудники проходили тесты с телефонов и других ПК:

### 1. В одной Wi‑Fi / локальной сети (офис, дом)

1. Узнайте IP вашего ПК:
   - Windows: `ipconfig` → IPv4 (например `192.168.1.42`)
   - Linux/Mac: `ip addr` / `ifconfig`
2. В `testing-api/.env` укажите:
   ```env
   BASE_URL=http://192.168.1.42:8001
   ```
3. Перезапустите: `docker compose up -d --build`
4. Разрешите порт **8001** в брандмауэре Windows
5. Назначьте тест в админке → отправьте сотруднику ссылку:
   ```
   http://192.168.1.42:8001/test/<access_token>
   ```
   Ссылку можно кинуть в Telegram, email, мессенджер — нужен только браузер.

### 2. Через интернет (удалённые сотрудники)

Нужен сервер с белым IP или доменом:

| Вариант | Когда использовать |
|---------|-------------------|
| VPS (Timeweb, Selectel, Hetzner…) | Постоянная работа, продакшен |
| ngrok / Cloudflare Tunnel | Быстрый тест без настройки роутера |

На сервере:
```bash
git clone ... && cd testing-api
cp .env.example .env
# BASE_URL=https://audit.ваша-компания.ru
docker compose up -d --build
```

Поставьте reverse-proxy (nginx + HTTPS) — сотрудники откроют `https://ваш-домен/test/...`.

### Как это устроено

- Каждая сессия = уникальная ссылка `/test/{access_token}` (UUID)
- Авторизация сотруднику **не нужна** — достаточно ссылки
- Telegram-бот шлёт ту же ссылку; `BASE_URL` должен быть **доступен с телефона сотрудника**, не `localhost`

### Чеклист если не открывается

- [ ] `BASE_URL` в `.env` — реальный IP/домен, не `localhost`
- [ ] Docker запущен: `docker compose ps`
- [ ] Порт 8001 открыт в файрволе
- [ ] Устройства в одной сети (для LAN) или сервер доступен из интернета
- [ ] Проверка: с телефона откройте `http://ВАШ_IP:8001/health` — должно быть `{"status":"ok"}`

## Примеры curl-запросов

### 1. Получить JWT-токен

```bash
curl -X POST http://localhost:8001/api/v1/auth/token \
  -H "Content-Type: application/json" \
  -d "{\"client_id\": \"telegram-bot\", \"client_secret\": \"bot-secret-key\"}"
```

Ответ: `{"access_token": "...", "token_type": "bearer"}`

Сохраните токен в переменную:

```bash
TOKEN="<access_token из ответа>"
```

### 2. Список тестов (JWT)

```bash
curl http://localhost:8001/api/v1/tests \
  -H "Authorization: Bearer $TOKEN"
```

### 3. Создать сессию тестирования (JWT)

```bash
curl -X POST http://localhost:8001/api/v1/test-sessions \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"employee_telegram_id\": 123456789, \"test_id\": 1}"
```

Ответ содержит `session_id`, `access_token`, `test_url`.

### 4. Статус сессии (JWT)

```bash
curl http://localhost:8001/api/v1/test-sessions/1 \
  -H "Authorization: Bearer $TOKEN"
```

### 5. Получить тест для прохождения (публичный, по access_token)

```bash
curl http://localhost:8001/api/v1/tests/<access_token>
```

### 6. Отправить ответы (публичный)

```bash
curl -X POST http://localhost:8001/api/v1/tests/<access_token>/submit \
  -H "Content-Type: application/json" \
  -d "{\"answers\": [{\"question_id\": 1, \"selected_option_id\": 1}]}"
```

### 7. Результат сессии (JWT, только после finished)

```bash
curl http://localhost:8001/api/v1/test-sessions/1/result \
  -H "Authorization: Bearer $TOKEN"
```

### 8. История сотрудника (JWT)

```bash
curl http://localhost:8001/api/v1/employees/123456789/history \
  -H "Authorization: Bearer $TOKEN"
```

### 9. Прохождение теста в браузере

Откройте URL из поля `test_url` ответа создания сессии, например:

```
http://localhost:8001/test/<access_token>
```

## Структура проекта

```
testing-api/
├── app/
│   ├── api/v1/          # Роутеры: auth, sessions, tests, employees
│   ├── core/            # config, security (JWT)
│   ├── db/              # SQLAlchemy session, Base
│   ├── models/          # ORM-модели
│   ├── schemas/         # Pydantic-схемы
│   ├── templates/       # HTML-страница теста
│   ├── main.py
│   └── seed.py
├── alembic/             # Миграции
├── tests/               # pytest
├── docker-compose.yml
└── Dockerfile
```

## API-эндпоинты

| Метод | Путь | Auth | Описание |
|---|---|---|---|
| POST | `/api/v1/auth/token` | — | OAuth2 Client Credentials → JWT |
| POST | `/api/v1/test-sessions` | JWT | Создать сессию |
| GET | `/api/v1/test-sessions/{id}` | JWT | Статус сессии |
| GET | `/api/v1/test-sessions/{id}/result` | JWT | Результат (finished) |
| GET | `/api/v1/tests` | JWT | Список тестов |
| GET | `/api/v1/tests/{access_token}` | — | Данные теста для прохождения |
| POST | `/api/v1/tests/{access_token}/submit` | — | Отправить ответы |
| GET | `/api/v1/employees/{telegram_id}/history` | JWT | История сотрудника |
| GET | `/test/{access_token}` | — | HTML-страница теста |

Порог сдачи: **score ≥ 70%**.
