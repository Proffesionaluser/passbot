import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from config import BOT_TOKEN, KICK_HOUR, KICK_MINUTE, CHANNEL_ID, SPREADSHEET_ID, RESEND_API_KEY, FROM_EMAIL
from handlers import router, kick_inactive_users

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


async def scheduled_kick(bot: Bot) -> None:
    if not CHANNEL_ID:
        logger.warning("Scheduled kick skipped — CHANNEL_ID is not configured")
        return
    logger.info("Scheduled kick started")
    kicked, failed, skipped = await kick_inactive_users(bot)
    logger.info(
        "Scheduled kick done: kicked=%s, failed=%s, skipped=%s",
        kicked, failed, skipped,
    )


async def main() -> None:
    missing = [
        name for name, val in [
            ("BOT_TOKEN", BOT_TOKEN),
            ("SPREADSHEET_ID", SPREADSHEET_ID),
            ("RESEND_API_KEY", RESEND_API_KEY),
            ("FROM_EMAIL", FROM_EMAIL),
        ]
        if not val
    ]
    if missing:
        raise ValueError(f"Required config not set: {', '.join(missing)}")

    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(router)

    scheduler = AsyncIOScheduler()
    scheduler.add_job(
        scheduled_kick,
        trigger="cron",
        hour=KICK_HOUR,
        minute=KICK_MINUTE,
        args=[bot],
        id="daily_kick",
        replace_existing=True,
    )
    scheduler.start()
    logger.info("Scheduler started — daily kick at %02d:%02d UTC", KICK_HOUR, KICK_MINUTE)

    logger.info("Bot starting...")
    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        scheduler.shutdown(wait=False)
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
