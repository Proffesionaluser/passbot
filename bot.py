import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from config import BOT_TOKEN, KICK_HOUR, KICK_MINUTE, validate_config
from handlers import router, kick_inactive_users

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


async def scheduled_kick(bot: Bot) -> None:
    logger.info("Scheduled kick started")
    try:
        kicked, failed, skipped = await kick_inactive_users(bot)
    except Exception as e:
        logger.error("Scheduled kick failed: %s", e)
        return
    logger.info(
        "Scheduled kick done: kicked=%s, failed=%s, skipped=%s",
        kicked, failed, skipped,
    )


async def main() -> None:
    missing = validate_config()
    if missing:
        raise RuntimeError(
            f"Missing required environment variables: {', '.join(missing)}"
        )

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
