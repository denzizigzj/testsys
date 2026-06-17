from pydantic_settings import BaseSettings, SettingsConfigDict





class Settings(BaseSettings):

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")



    DATABASE_URL: str = "postgresql://testing:testing@localhost:5433/testing_db"

    JWT_SECRET: str = "change-me-in-production"

    JWT_ALGORITHM: str = "HS256"

    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    JWT_CLIENT_ID: str = "telegram-bot"

    JWT_CLIENT_SECRET: str = "bot-secret-key"

    BASE_URL: str = "http://localhost:8001"



    ADMIN_USERNAME: str = "admin"

    ADMIN_PASSWORD: str = "admin123"

    ADMIN_TELEGRAM_ID: int = 0

    SESSION_SECRET: str = "change-me-session-secret"

    PASS_THRESHOLD: float = 70.0



    UPLOAD_DIR: str = "uploads"

    MAX_UPLOAD_SIZE_MB: int = 10



    SMTP_HOST: str = ""

    SMTP_PORT: int = 587

    SMTP_USER: str = ""

    SMTP_PASSWORD: str = ""

    SMTP_FROM: str = "noreply@audittest.local"

    SMTP_USE_TLS: bool = True



    TELEGRAM_BOT_TOKEN: str = ""



    REMINDER_ENABLED: bool = True





settings = Settings()

