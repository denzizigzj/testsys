## TestSys — модуль аутентификации и авторизации

Полноценное приложение для онлайн-системы тестирования TestSys, реализующее только модуль аутентификации и авторизации.

### Стек
- **Backend**: Django 4.2, Django REST Framework, PostgreSQL, JWT (djangorestframework-simplejwt)
- **Frontend**: React 18, React Router v6, Axios

---

## 1. Запуск через Docker Compose (рекомендуется)

Требования:
- установлен Docker и Docker Compose

Шаги:

1. Переменные окружения для Django читаются из **`backend/.env`** (файл создаётся вручную, часто копируют из `.env.example`: `cp .env.example .env`). Код **не** подставляет `.env.example` автоматически — нужен именно `.env`. Сервис `backend` в Docker Compose подключает этот же файл через **`env_file`**, в том числе для **`LLM_*`** (раньше пустые `${LLM_API_KEY}` из compose могли мешать, если ключ был только в `backend/.env`). Корневой `.env` рядом с `docker-compose.yml` по-прежнему нужен только для подстановки в самом YAML (`${POSTGRES_*}` и т.д.).
   ```bash
   cd backend
   cp .env.example .env
   # отредактируйте backend/.env (SECRET_KEY, БД, LLM_* и т.д.)
   cd ..
   ```

   Для **Ollama** (локальная LLM) пропишите в `backend/.env`:
   - `LLM_API_URL=http://host.docker.internal:11434/v1/chat/completions`
   - `LLM_MODEL=llama3.2:1b` (если мало RAM) или `llama3.2:3b` (если хватает RAM)
   - `LLM_NO_AUTH=true`
   - (если ловите таймауты) `LLM_TIMEOUT_SECONDS=360` и/или `LLM_MAX_TOKENS=900`

   И поставьте модель на хосте:
   ```bash
   ollama pull llama3.2:1b
   # (опционально) если хватает памяти:
   # ollama pull llama3.2:3b
   ```

2. Запустите сервисы:
   ```bash
   docker-compose up --build
   ```

3. Приложения будут доступны по адресам:
- Backend (Django API): `http://localhost:8000`
- Frontend (React): `http://localhost:3000`

4. Для создания суперпользователя (админ Django):
   ```bash
   docker-compose exec backend python manage.py createsuperuser
   ```

---

## 2. Локальный запуск без Docker

### 2.1. Backend (Django)

Требования:
- Python 3.11+
- PostgreSQL

1. Установите и настройте БД PostgreSQL (создайте базу, пользователя и пароль).

2. Перейдите в каталог `backend` и настройте виртуальное окружение:
   ```bash
   cd backend
   python -m venv venv
   venv\Scripts\activate  # Windows
   # source venv/bin/activate  # Linux / macOS
   ```

3. Установите зависимости:
   ```bash
   pip install -r requirements.txt
   ```

4. Скопируйте и настройте переменные окружения:
   ```bash
   cp .env.example .env
   # отредактируйте .env, указав настройки PostgreSQL и SECRET_KEY
   ```

5. Примените миграции и создайте суперпользователя (опционально):
   ```bash
   python manage.py migrate
   python manage.py createsuperuser
   ```

6. Запустите сервер разработки:
   ```bash
   python manage.py runserver 0.0.0.0:8000
   ```

### 2.2. Frontend (React)

Требования:
- Node.js 18+

1. Перейдите в каталог `frontend`:
   ```bash
   cd frontend
   npm install
   ```

2. При необходимости создайте `frontend/.env` (не путать с `.env.example`):
   ```bash
   # Пример: если API не на localhost:8000
   echo REACT_APP_API_URL=http://localhost:8000/api > .env
   ```

3. Запустите dev-сервер:
   ```bash
   npm start
   ```

4. Откройте в браузере: `http://localhost:3000`

---

## 3. API эндпоинты (аутентификация)

Базовый URL API: `http://localhost:8000/api`

- **POST** `/auth/register/` — регистрация пользователя  
  Поля: `username`, `email`, `password`, `password_confirm`, `full_name` (опц.), `role` (`teacher` / `student`)  
  - 201: `{ "message": "Пользователь успешно зарегистрирован." }`  
  - 400: ошибки валидации по полям (сообщения на русском)

- **POST** `/auth/login/` — вход по email и паролю  
  При успехе:
  - тело ответа: `{ "access": "<JWT_ACCESS_TOKEN>", "user": { id, username, email, full_name, role } }`
  - HttpOnly cookie: `refresh_token` (на 7 дней)
  При ошибке:
  - 401: `{ "detail": "Неверный email или пароль." }`
  - 429: `{ "detail": "Слишком много попыток входа. Попробуйте позже." }`

- **POST** `/auth/logout/` — выход, блэклист refresh токена (по cookie)  
  Требует авторизации (валидный access токен).

- **POST** `/auth/token/refresh/` — обновление access токена  
  - использует refresh токен из HttpOnly cookie  
  - 200: `{ "access": "<NEW_JWT_ACCESS_TOKEN>" }`

- **GET** `/auth/me/` — информация о текущем пользователе  
  Требует авторизации. Возвращает: `id`, `username`, `email`, `full_name`, `role`.

---

## 4. Поведение фронтенда

- **/register**
  - Форма: `username`, `email`, `password`, `password_confirm`, `full_name`, `role` (teacher/student).
  - Клиентская валидация: пустые поля, формат email, пароль (мин. 8 символов, 1 цифра, 1 заглавная), совпадение паролей.
  - Ошибки по полям отображаются красным под полем.
  - При успехе — редирект на `/login` с сообщением об успешной регистрации.

- **/login**
  - Форма: `email`, `password`, чекбокс `Запомнить меня` (для UX, refresh токен всё равно в HttpOnly cookie).
  - При успехе:
    - если есть параметр `next` в URL — редирект туда,
    - иначе:  
      - роль `teacher` → `/dashboard/teacher`  
      - роль `student` → `/dashboard/student`
  - При неудаче отображается только общее сообщение: **«Неверный email или пароль.»**

- **/dashboard/teacher**
  - Защищённый роут + проверка роли `teacher`.
  - Текст: «Добро пожаловать, [username]! Роль: Учитель» и заглушка «Модуль управления тестами скоро будет доступен».

- **/dashboard/student**
  - Защищённый роут + проверка роли `student`.
  - Текст: «Добро пожаловать, [username]! Роль: Студент» и заглушка «Модуль доступных тестов скоро будет доступен».

- **/403**
  - Страница «Доступ запрещен».

### Защита роутов

- Компонент `ProtectedRoute`:
  - если нет валидного JWT (пользователь не загружен) → редирект на `/login?next=[current_url]`

- Компонент `RoleRoute`:
  - если роль пользователя не соответствует требуемой → редирект на `/403`

### Состояние аутентификации

- access токен хранится **в памяти** (контекст `AuthContext`).
- refresh токен хранится в **HttpOnly cookie** (устанавливается бэкендом).
- при загрузке приложения фронтенд:
  1. запрашивает CSRF cookie (`GET /api/auth/csrf/`);
  2. пытается «тихо» обновить access токен (`POST /api/auth/token/refresh/`);
  3. при успехе запрашивает `/api/auth/me/` и восстанавливает пользователя; иначе — пользователь считается неавторизованным.
- Axios-интерцептор:
  - при ответе 401 пытается один раз обновить токен через `/api/auth/token/refresh/`;
  - при неудаче — разлогинивает пользователя.

---

## 5. Безопасность

- CSRF защита включена (Django CSRF + HttpOnly refresh токен).
- JWT используется для авторизации (access в заголовке `Authorization: Bearer ...`, refresh — только в cookie).
- Все запросы к БД выполняются через Django ORM (без сырых SQL).
- DRF сериализаторы экранируют данные и защищают от XSS.
- CORS настроен на `http://localhost:3000` с поддержкой `credentials`.

