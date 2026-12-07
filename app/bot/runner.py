from __future__ import annotations

import hashlib
import logging

from aiogram import Bot, Dispatcher
from aiogram.types import BotCommand

from app.bot.admin_handlers import router as admin_router
from app.bot.client_handlers import router as client_router
from app.bot.helpers import refresh_channel_member_count
from app.bot.storage import DatabaseFSMStorage
from app.config import Settings
from app.database import Database

logger = logging.getLogger(__name__)


def derive_webhook_secret(bot_token: str) -> str:
    return hashlib.sha256(f"prime:{bot_token}".encode("utf-8")).hexdigest()[:32]


def create_bot_and_dispatcher(db: Database, settings: Settings) -> tuple[Bot, Dispatcher]:
    bot = Bot(token=settings.bot_token)
    dp = Dispatcher(storage=DatabaseFSMStorage(db))
    dp["db"] = db
    dp["settings"] = settings
    dp.include_router(admin_router)
    dp.include_router(client_router)
    return bot, dp


async def configure_bot_startup(bot: Bot, db: Database, settings: Settings) -> None:
    await bot.set_my_commands(
        [
            BotCommand(command="start", description="Головне меню та пошук нерухомості"),
            BotCommand(command="support", description="Підтримка та контакти"),
            BotCommand(command="admin", description="Кабінет Ангеліни (додати/редагувати)"),
            BotCommand(command="myid", description="Дізнатися свій Telegram ID"),
        ]
    )
    await refresh_channel_member_count(bot, db, settings)
    me = await bot.get_me()
    logger.info("Telegram bot ready as @%s", me.username)


async def register_bot_webhook(
    bot: Bot,
    dp: Dispatcher,
    db: Database,
    settings: Settings,
    *,
    webhook_url_override: str | None = None,
) -> None:
    try:
        await configure_bot_startup(bot, db, settings)
        webhook_url = webhook_url_override or f"{settings.public_url.rstrip('/')}/telegram/webhook"
        await bot.set_webhook(
            url=webhook_url,
            secret_token=derive_webhook_secret(settings.bot_token),
            allowed_updates=dp.resolve_used_update_types(),
            drop_pending_updates=False,
        )
        logger.info("Telegram webhook active at %s", webhook_url)
    except Exception as exc:
        logger.exception("Telegram webhook setup failed: %s", exc)


async def start_bot_polling(bot: Bot, dp: Dispatcher) -> None:
    try:
        await bot.delete_webhook(drop_pending_updates=False)
        await configure_bot_startup(bot, dp["db"], dp["settings"])
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    except Exception as exc:
        logger.exception("Telegram bot polling stopped: %s", exc)
