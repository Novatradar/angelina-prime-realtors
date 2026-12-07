from __future__ import annotations

import asyncio
import logging
import sys
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from aiogram import Bot
from fastapi import Request

from app.bot.runner import (
    create_bot_and_dispatcher,
    derive_webhook_secret,
    register_bot_webhook,
)
from app.config import load_settings
from app.database import Database
from app.seed import seed_initial_data
from app.web.routes import create_web_app

logger = logging.getLogger(__name__)

settings = load_settings()
db = Database(settings.db_path, database_url=settings.database_url)
bot_holder: dict[str, Any] = {
    "bot": None,
    "username": "",
    "dp": None,
    "webhook_secret": derive_webhook_secret(settings.bot_token) if settings.bot_token else "",
    "loop": None,
}
_state: dict[str, Any] = {"db_ready": False, "webhook_checked": False}

app = create_web_app(db, settings, bot_holder=bot_holder)


@app.middleware("http")
async def _vercel_bootstrap(request: Request, call_next: Any) -> Any:
    loop = asyncio.get_running_loop()

    if not _state["db_ready"]:
        await db.init_db()
        await seed_initial_data(db, settings)
        _state["db_ready"] = True

    if settings.bot_token:
        if bot_holder.get("dp") is None:
            bot, dp = create_bot_and_dispatcher(db, settings)
            bot_holder["bot"] = bot
            bot_holder["dp"] = dp
            bot_holder["loop"] = loop
        elif bot_holder.get("loop") is not loop:
            bot_holder["bot"] = Bot(token=settings.bot_token)
            bot_holder["loop"] = loop
        bot_holder["webhook_secret"] = derive_webhook_secret(settings.bot_token)

    if (
        not _state["webhook_checked"]
        and settings.bot_token
        and request.url.path != "/telegram/webhook"
    ):
        _state["webhook_checked"] = True
        base_url = settings.public_url
        if not base_url.startswith("https://"):
            req_base = str(request.base_url).rstrip("/")
            if req_base.startswith("https://"):
                base_url = req_base
        if base_url.startswith("https://"):
            webhook_url = f"{base_url}/telegram/webhook"
            bot = bot_holder["bot"]
            dp = bot_holder["dp"]
            try:
                info = await bot.get_webhook_info()
                if info.url != webhook_url:
                    await register_bot_webhook(bot, dp, db, settings, webhook_url_override=webhook_url)
            except Exception as exc:
                logger.warning("Webhook auto-check skipped: %s", exc)

    return await call_next(request)
