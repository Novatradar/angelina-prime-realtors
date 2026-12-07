from __future__ import annotations

import asyncio
import logging
from typing import Any

import uvicorn

from app.bot.runner import (
    create_bot_and_dispatcher,
    derive_webhook_secret,
    register_bot_webhook,
    start_bot_polling,
)
from app.config import load_settings
from app.database import Database
from app.seed import seed_initial_data
from app.web.routes import create_web_app

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


async def main() -> None:
    settings = load_settings()
    db = Database(settings.db_path, database_url=settings.database_url)
    await db.init_db()
    await seed_initial_data(db, settings)

    bot_holder: dict[str, Any] = {"bot": None, "username": "", "dp": None, "webhook_secret": ""}
    web_app = create_web_app(db, settings, bot_holder=bot_holder)

    config = uvicorn.Config(
        web_app,
        host=settings.host,
        port=settings.port,
        log_level="info",
    )
    server = uvicorn.Server(config)

    tasks: list[asyncio.Task[Any]] = [asyncio.create_task(server.serve())]

    if settings.bot_token:
        bot, dp = create_bot_and_dispatcher(db, settings)
        bot_holder["bot"] = bot
        bot_holder["dp"] = dp
        bot_holder["webhook_secret"] = derive_webhook_secret(settings.bot_token)
        try:
            me = await bot.get_me()
            bot_holder["username"] = me.username or ""
        except Exception as exc:
            logger.warning("Could not fetch bot username yet: %s", exc)

        if settings.public_url.startswith("https://"):
            tasks.append(asyncio.create_task(register_bot_webhook(bot, dp, db, settings)))
        else:
            tasks.append(asyncio.create_task(start_bot_polling(bot, dp)))
    else:
        logger.warning(
            "BOT_TOKEN is empty. Running web portfolio only at http://%s:%s. "
            "Add BOT_TOKEN to .env to enable the Telegram bot.",
            settings.host,
            settings.port,
        )

    try:
        await asyncio.gather(*tasks)
    finally:
        if bot_holder.get("bot") is not None:
            await bot_holder["bot"].session.close()
        await db.close()


if __name__ == "__main__":
    asyncio.run(main())
