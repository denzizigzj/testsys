import asyncio
import logging
import sys

from telegram.error import NetworkError, TimedOut

from bot.config import settings
from bot.handlers import build_application


def main() -> None:
    logging.basicConfig(
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        level=logging.INFO,
        stream=sys.stdout,
    )

    app = build_application()
    logging.getLogger(__name__).info("Telegram bot started (polling)")
    try:
        app.run_polling(allowed_updates=["message", "callback_query"])
    except (TimedOut, NetworkError) as exc:
        proxy_hint = (
            f"\nПрокси задан: {settings.TELEGRAM_PROXY_URL}"
            if settings.TELEGRAM_PROXY_URL
            else "\nДобавьте в .env прокси, например:\n"
            "TELEGRAM_PROXY_URL=socks5://127.0.0.1:1080"
        )
        raise SystemExit(
            "Не удалось подключиться к Telegram API (api.telegram.org).\n"
            "Проверьте интернет, VPN или прокси."
            f"{proxy_hint}\n\nОшибка: {exc}"
        ) from exc


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    main()
