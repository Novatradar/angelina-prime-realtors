from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from aiogram import Bot
from aiogram.types import FSInputFile, InlineKeyboardMarkup, InputMediaPhoto

from app.config import Settings
from app.database import Database
from app.texts import build_share_url, escape_html, format_property_caption

logger = logging.getLogger(__name__)


def resolve_photo_source(media_item: dict[str, Any], uploads_dir: Path) -> str | FSInputFile | None:
    file_id = media_item.get("telegram_file_id")
    if file_id:
        return file_id
    rel_path = media_item.get("file_path")
    if rel_path:
        full_path = uploads_dir / rel_path
        if full_path.exists():
            return FSInputFile(full_path)
    return None


async def refresh_channel_member_count(bot: Bot | None, db: Database, settings: Settings) -> int:
    profile = await db.get_profile()
    stored = int(profile.get("channel_members_count") or 0) if str(profile.get("channel_members_count", "0")).isdigit() else 0
    if bot is None or not settings.channel_id:
        return stored
    try:
        count = await bot.get_chat_member_count(settings.channel_id)
        await db.set_profile_field("channel_members_count", str(count))
        return int(count)
    except Exception as exc:
        logger.warning("Failed to fetch channel member count: %s", exc)
        return stored


async def send_property_message(
    bot: Bot,
    chat_id: int | str,
    prop: dict[str, Any],
    settings: Settings,
    reply_markup: InlineKeyboardMarkup | None = None,
    *,
    include_description: bool = True,
    profile: dict[str, str] | None = None,
) -> None:
    caption = format_property_caption(prop, include_description=include_description, profile=profile)
    media = prop.get("media") or []

    if media:
        source = resolve_photo_source(media[0], settings.uploads_dir)
        if source is not None:
            if len(caption) <= 1024:
                await bot.send_photo(
                    chat_id=chat_id,
                    photo=source,
                    caption=caption,
                    parse_mode="HTML",
                    reply_markup=reply_markup,
                    protect_content=False,
                )
                return
            await bot.send_photo(chat_id=chat_id, photo=source, protect_content=False)

    await bot.send_message(
        chat_id=chat_id,
        text=caption,
        parse_mode="HTML",
        reply_markup=reply_markup,
        protect_content=False,
    )


async def send_property_gallery(
    bot: Bot,
    chat_id: int | str,
    prop: dict[str, Any],
    settings: Settings,
) -> bool:
    media = prop.get("media") or []
    if len(media) <= 1:
        return False
    group: list[InputMediaPhoto] = []
    for item in media[:10]:
        source = resolve_photo_source(item, settings.uploads_dir)
        if source is not None:
            group.append(InputMediaPhoto(media=source))
    if not group:
        return False
    await bot.send_media_group(chat_id=chat_id, media=group, protect_content=False)
    return True


async def notify_admins_of_inquiry(
    bot: Bot | None,
    settings: Settings,
    *,
    full_name: str,
    username: str | None,
    contact_info: str,
    note: str | None,
    prop: dict[str, Any] | None,
    source_label: str,
) -> None:
    if bot is None or not settings.admin_ids:
        return

    lines = [f"<b>Новий запит ({escape_html(source_label)})</b>", ""]
    if prop:
        lines.append(f"<b>Об'єкт:</b> {escape_html(prop['title'])} (#{prop['id']})")
        lines.append(f"{escape_html(prop.get('city_name', ''))}, {escape_html(prop.get('area_name', ''))}")
    else:
        lines.append("<b>Тип:</b> Персональна консультація")

    lines.append(f"<b>Клієнт:</b> {escape_html(full_name)}")
    if username:
        lines.append(f"<b>Telegram:</b> @{escape_html(username.lstrip('@'))}")
    lines.append(f"<b>Контакт:</b> {escape_html(contact_info)}")
    if note:
        lines.append(f"<b>Коментар:</b> {escape_html(note)}")

    text = "\n".join(lines)
    for admin_id in settings.admin_ids:
        try:
            await bot.send_message(chat_id=admin_id, text=text, parse_mode="HTML")
        except Exception as exc:
            logger.warning("Failed to notify admin %s: %s", admin_id, exc)


async def broadcast_new_property(
    bot: Bot,
    db: Database,
    settings: Settings,
    prop: dict[str, Any],
    *,
    post_to_channel: bool,
    notify_vip: bool,
) -> tuple[bool, int]:
    channel_sent = False
    vip_count = 0

    me = await bot.get_me()
    bot_username = me.username

    from aiogram.types import InlineKeyboardButton
    from aiogram.utils.keyboard import InlineKeyboardBuilder

    kb_builder = InlineKeyboardBuilder()
    if bot_username:
        kb_builder.row(
            InlineKeyboardButton(
                text="Деталі та запис на перегляд",
                url=f"https://t.me/{bot_username}?start=prop_{prop['id']}",
            )
        )
    if settings.public_url.startswith("https://"):
        kb_builder.row(
            InlineKeyboardButton(
                text="Переглянути на сторінці",
                url=f"{settings.public_url}/property/{prop['id']}",
            )
        )
    kb_builder.row(
        InlineKeyboardButton(
            text="Переслати / Поділитися",
            url=build_share_url(prop, bot_username=bot_username, public_url=settings.public_url),
        )
    )
    markup = kb_builder.as_markup() if kb_builder.buttons else None

    profile = await db.get_profile()
    if post_to_channel and settings.channel_id:
        try:
            await send_property_message(
                bot,
                settings.channel_id,
                prop,
                settings,
                reply_markup=markup,
                profile=profile,
            )
            channel_sent = True
        except Exception as exc:
            logger.warning("Channel post failed: %s", exc)

    if notify_vip:
        subscribers = await db.list_active_subscribers()
        for uid in subscribers:
            if uid in settings.admin_ids:
                continue
            try:
                await send_property_message(
                    bot,
                    uid,
                    prop,
                    settings,
                    reply_markup=markup,
                    profile=profile,
                )
                vip_count += 1
            except Exception as exc:
                logger.warning("VIP alert to %s failed: %s", uid, exc)

    return channel_sent, vip_count
