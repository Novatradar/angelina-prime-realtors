from __future__ import annotations

import logging

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand

from app.bot.admin_handlers import router as admin_router
from app.bot.client_handlers import router as client_router
from app.bot.helpers import refresh_channel_member_count
from app.config import Settings
from app.database import Database

logger = logging.getLogger(__name__)


def create_bot_and_dispatcher(db: Database, settings: Settings) -> tuple[Bot, Dispatcher]:
    bot = Bot(token=settings.bot_token)
    dp = Dispatcher(storage=MemoryStorage())
    dp["db"] = db
    dp["settings"] = settings
    dp.include_router(admin_router)
    dp.include_router(client_router)
    return bot, dp


async def start_bot_polling(bot: Bot, dp: Dispatcher) -> None:
    try:
        await bot.set_my_commands(
            [
                BotCommand(command="start", description="Головне меню та пошук нерухомості"),
                BotCommand(command="support", description="Підтримка та контакти"),
                BotCommand(command="admin", description="Кабінет Ангеліни (додати/редагувати)"),
                BotCommand(command="myid", description="Дізнатися свій Telegram ID"),
            ]
        )
        await refresh_channel_member_count(bot, dp["db"], dp["settings"])
        me = await bot.get_me()
        logger.info("Telegram bot started as @%s", me.username)
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    except Exception as exc:
        logger.exception("Telegram bot polling stopped: %s", exc)
