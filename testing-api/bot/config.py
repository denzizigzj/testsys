from pydantic_settings import BaseSettings, SettingsConfigDict


class BotSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    TELEGRAM_BOT_TOKEN: str = ""
    # HTTP/SOCKS5-прокси для доступа к api.telegram.org (если сеть блокирует Telegram)
    TELEGRAM_PROXY_URL: str = ""
    API_BASE_URL: str = "http://localhost:8001"
    BASE_URL: str = "http://localhost:8001"
    JWT_CLIENT_ID: str = "telegram-bot"
    JWT_CLIENT_SECRET: str = "bot-secret-key"


settings = BotSettings()
