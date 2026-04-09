import asyncio
import contextlib
import os

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

from bot.api import FinanceApiClient
from bot.handlers import create_router


BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
BACKEND_URL = os.getenv("BACKEND_URL", "http://127.0.0.1:8000")
REMINDER_INTERVAL_SECONDS = int(os.getenv("FINANCE_REMINDER_INTERVAL_SECONDS", "3600"))


async def main() -> None:
    if not BOT_TOKEN:
        raise RuntimeError("Укажи TELEGRAM_BOT_TOKEN перед запуском бота.")

    bot = Bot(BOT_TOKEN)
    dispatcher = Dispatcher(storage=MemoryStorage())
    api = FinanceApiClient(base_url=BACKEND_URL)
    dispatcher.include_router(create_router(api))
    reminder_task = asyncio.create_task(run_reminder_scheduler(bot, api))
    try:
        await dispatcher.start_polling(bot)
    finally:
        reminder_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await reminder_task


async def run_reminder_scheduler(bot: Bot, api: FinanceApiClient) -> None:
    while True:
        try:
            payload = await api.dispatch_reminders()
            for item in payload.get("items", []):
                await bot.send_message(item["telegram_user_id"], item["text"])
        except Exception:
            pass
        await asyncio.sleep(REMINDER_INTERVAL_SECONDS)


if __name__ == "__main__":
    asyncio.run(main())
