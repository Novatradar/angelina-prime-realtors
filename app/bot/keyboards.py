from __future__ import annotations

from typing import Any

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from app.texts import PROPERTY_TYPE_LABELS, PROPERTY_TYPE_PLURAL, format_usd


def main_menu_keyboard(
    is_subscribed: bool,
    is_admin: bool,
    public_url: str | None = None,
    channel_id: str | None = None,
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="Обрати нерухомість", callback_data="search:start"),
    )
    builder.row(
        InlineKeyboardButton(text="Купити", callback_data="quick:sale"),
        InlineKeyboardButton(text="Орендувати", callback_data="quick:rent"),
    )
    alert_text = "Вимкнути сповіщення про нові об'єкти" if is_subscribed else "Сповіщення про нові об'єкти"
    builder.row(
        InlineKeyboardButton(text=alert_text, callback_data="sub:toggle"),
    )
    if channel_id and channel_id.startswith("@"):
        builder.row(
            InlineKeyboardButton(
                text="Приєднатися до каналу (безкоштовно)",
                url=f"https://t.me/{channel_id.lstrip('@')}",
            )
        )
    builder.row(
        InlineKeyboardButton(text="Про Ангеліну", callback_data="bio:view"),
        InlineKeyboardButton(text="Підтримка", callback_data="support:menu"),
    )
    builder.row(
        InlineKeyboardButton(text="Зв'язатися", callback_data="contact:direct"),
    )
    if public_url and public_url.startswith("https://"):
        builder.row(
            InlineKeyboardButton(text="Відкрити портфоліо", url=public_url),
        )
    if is_admin:
        builder.row(
            InlineKeyboardButton(text="Кабінет Ангеліни", callback_data="adm:menu"),
        )
    return builder.as_markup()


def deal_type_keyboard(prefix: str = "search_deal", include_back: bool = True) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="Продаж", callback_data=f"{prefix}:sale"),
        InlineKeyboardButton(text="Оренда", callback_data=f"{prefix}:rent"),
    )
    if prefix.startswith("search"):
        builder.row(InlineKeyboardButton(text="Усі угоди", callback_data=f"{prefix}:all"))
    if include_back:
        back_cb = "menu:home" if prefix.startswith("search") else "adm:menu"
        builder.row(InlineKeyboardButton(text="← Назад", callback_data=back_cb))
    return builder.as_markup()


def property_type_keyboard(
    prefix: str = "search_ptype",
    include_all: bool = True,
    back_cb: str = "search:start",
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    types_order = ["apartment", "house", "office", "parking", "storage"]
    buttons = [
        InlineKeyboardButton(
            text=PROPERTY_TYPE_PLURAL[t] if include_all else PROPERTY_TYPE_LABELS[t],
            callback_data=f"{prefix}:{t}",
        )
        for t in types_order
    ]
    builder.row(buttons[0], buttons[1])
    builder.row(buttons[2], buttons[3])
    builder.row(buttons[4])
    if include_all:
        builder.row(InlineKeyboardButton(text="Усі категорії", callback_data=f"{prefix}:all"))
    builder.row(InlineKeyboardButton(text="← Назад", callback_data=back_cb))
    return builder.as_markup()


def location_list_keyboard(
    items: list[dict[str, Any]],
    prefix: str,
    back_cb: str,
    *,
    include_all: bool = False,
    all_label: str = "Усі локації",
    add_cb: str | None = None,
    add_label: str = "+ Додати нову",
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for item in items:
        builder.row(
            InlineKeyboardButton(
                text=item["name"],
                callback_data=f"{prefix}:{item['id']}",
            )
        )
    if include_all:
        builder.row(InlineKeyboardButton(text=all_label, callback_data=f"{prefix}:all"))
    if add_cb:
        builder.row(InlineKeyboardButton(text=add_label, callback_data=add_cb))
    builder.row(InlineKeyboardButton(text="← Назад", callback_data=back_cb))
    return builder.as_markup()


def property_card_keyboard(
    prop_id: int,
    index: int,
    total: int,
    *,
    public_url: str | None = None,
    share_url: str | None = None,
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    if total > 1:
        prev_idx = (index - 1) % total
        next_idx = (index + 1) % total
        builder.row(
            InlineKeyboardButton(text="← Попередній", callback_data=f"res:page:{prev_idx}"),
            InlineKeyboardButton(text=f"{index + 1} / {total}", callback_data="res:noop"),
            InlineKeyboardButton(text="Наступний →", callback_data=f"res:page:{next_idx}"),
        )
    builder.row(
        InlineKeyboardButton(text="Замовити приватний перегляд", callback_data=f"inquire:{prop_id}"),
    )
    if share_url:
        builder.row(
            InlineKeyboardButton(text="Переслати / Поділитися", url=share_url),
        )
    builder.row(
        InlineKeyboardButton(text=f"Підтримка по #{prop_id}", callback_data=f"support:{prop_id}"),
    )
    if public_url and public_url.startswith("https://"):
        builder.row(
            InlineKeyboardButton(text="Детальніше на сторінці", url=f"{public_url}/property/{prop_id}"),
        )
    builder.row(
        InlineKeyboardButton(text="Новий пошук", callback_data="search:start"),
        InlineKeyboardButton(text="Меню", callback_data="menu:home"),
    )
    return builder.as_markup()


def bio_keyboard(telegram_handle: str | None = None, public_url: str | None = None) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    clean_handle = (telegram_handle or "").lstrip("@").strip()
    if clean_handle:
        builder.row(
            InlineKeyboardButton(text="Написати Ангеліні особисто", url=f"https://t.me/{clean_handle}"),
        )
    builder.row(
        InlineKeyboardButton(text="Залишити запит у боті", callback_data="contact:direct"),
    )
    if public_url and public_url.startswith("https://"):
        builder.row(
            InlineKeyboardButton(text="Сторінка портфоліо", url=public_url),
        )
    builder.row(
        InlineKeyboardButton(text="До каталогу", callback_data="search:start"),
        InlineKeyboardButton(text="Меню", callback_data="menu:home"),
    )
    return builder.as_markup()


# ---------- Admin Keyboards ----------


def admin_menu_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="+ Додати об'єкт", callback_data="adm:add"),
    )
    builder.row(
        InlineKeyboardButton(text="Мої об'єкти", callback_data="adm:list"),
        InlineKeyboardButton(text="Редагувати Біо", callback_data="adm:bio"),
    )
    builder.row(
        InlineKeyboardButton(text="Курс USD / UAH", callback_data="adm:rate"),
        InlineKeyboardButton(text="Статистика", callback_data="adm:stats"),
    )
    builder.row(
        InlineKeyboardButton(text="До меню клієнта", callback_data="menu:home"),
    )
    return builder.as_markup()


def admin_skip_keyboard(skip_cb: str, cancel_cb: str = "adm:cancel") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="Пропустити →", callback_data=skip_cb))
    builder.row(InlineKeyboardButton(text="Скасувати", callback_data=cancel_cb))
    return builder.as_markup()


def admin_cancel_keyboard(cancel_cb: str = "adm:cancel") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="Скасувати", callback_data=cancel_cb))
    return builder.as_markup()


def admin_yes_no_keyboard(prefix: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="Так", callback_data=f"{prefix}:yes"),
        InlineKeyboardButton(text="Ні", callback_data=f"{prefix}:no"),
    )
    builder.row(InlineKeyboardButton(text="Пропустити →", callback_data=f"{prefix}:skip"))
    builder.row(InlineKeyboardButton(text="Скасувати", callback_data="adm:cancel"))
    return builder.as_markup()


def admin_uah_auto_keyboard(suggested_uah: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    formatted = f"{suggested_uah:,}".replace(",", " ")
    builder.row(
        InlineKeyboardButton(text=f"Авто: {formatted} ₴", callback_data=f"adm_uah_auto:{suggested_uah}"),
    )
    builder.row(InlineKeyboardButton(text="Скасувати", callback_data="adm:cancel"))
    return builder.as_markup()


def admin_photos_keyboard(photo_count: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    if photo_count > 0:
        builder.row(
            InlineKeyboardButton(text=f"Готово ({photo_count} фото) — Далі", callback_data="adm_photos:done"),
        )
    else:
        builder.row(
            InlineKeyboardButton(text="Пропустити без фото →", callback_data="adm_photos:done"),
        )
    builder.row(InlineKeyboardButton(text="Скасувати", callback_data="adm:cancel"))
    return builder.as_markup()


def admin_publish_keyboard(post_to_channel: bool, notify_vip: bool, has_channel: bool) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    if has_channel:
        ch_mark = "[Так]" if post_to_channel else "[Ні]"
        builder.row(
            InlineKeyboardButton(text=f"{ch_mark} Публікувати в Telegram-канал", callback_data="adm_pub:toggle_channel"),
        )
    vip_mark = "[Так]" if notify_vip else "[Ні]"
    builder.row(
        InlineKeyboardButton(text=f"{vip_mark} Сповістити підписників бота", callback_data="adm_pub:toggle_vip"),
    )
    builder.row(
        InlineKeyboardButton(text="Опублікувати зараз", callback_data="adm_pub:confirm"),
    )
    builder.row(
        InlineKeyboardButton(text="Скасувати", callback_data="adm:cancel"),
    )
    return builder.as_markup()


def admin_properties_list_keyboard(props: list[dict[str, Any]]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for p in props:
        status_tag = "Активний" if p["status"] == "active" else "Архів"
        price_str = format_usd(p["price_usd"])
        short_title = (p["title"][:22] + "…") if len(p["title"]) > 23 else p["title"]
        builder.row(
            InlineKeyboardButton(
                text=f"#{p['id']} [{status_tag}] {short_title} ({price_str})",
                callback_data=f"adm_prop:{p['id']}",
            )
        )
    builder.row(InlineKeyboardButton(text="← До адмін-меню", callback_data="adm:menu"))
    return builder.as_markup()


def admin_property_manage_keyboard(prop: dict[str, Any]) -> InlineKeyboardMarkup:
    pid = prop["id"]
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="Змінити ціну (USD/UAH)", callback_data=f"adm_edit_price:{pid}"),
    )
    if prop["status"] == "active":
        closed_label = "Позначити як Продано" if prop["deal_type"] == "sale" else "Позначити як Орендовано"
        closed_status = "sold" if prop["deal_type"] == "sale" else "rented"
        builder.row(
            InlineKeyboardButton(text=closed_label, callback_data=f"adm_status:{pid}:{closed_status}"),
        )
    else:
        builder.row(
            InlineKeyboardButton(text="Повернути в Активні", callback_data=f"adm_status:{pid}:active"),
        )
    builder.row(
        InlineKeyboardButton(text="Видалити об'єкт", callback_data=f"adm_del_ask:{pid}"),
    )
    builder.row(
        InlineKeyboardButton(text="← До списку об'єктів", callback_data="adm:list"),
    )
    return builder.as_markup()


def admin_delete_confirm_keyboard(prop_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="Так, видалити назавжди", callback_data=f"adm_del_yes:{prop_id}"),
        InlineKeyboardButton(text="Скасувати", callback_data=f"adm_prop:{prop_id}"),
    )
    return builder.as_markup()


def admin_bio_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="Назва бренду", callback_data="adm_bio_edit:brand_name"))
    builder.row(InlineKeyboardButton(text="Слоган (підзаголовок)", callback_data="adm_bio_edit:tagline"))
    builder.row(InlineKeyboardButton(text="Основний текст Біо", callback_data="adm_bio_edit:bio_text"))
    builder.row(
        InlineKeyboardButton(text="Досвід", callback_data="adm_bio_edit:experience_years"),
        InlineKeyboardButton(text="Фокус", callback_data="adm_bio_edit:deals_highlight"),
    )
    builder.row(
        InlineKeyboardButton(text="Telegram", callback_data="adm_bio_edit:telegram_handle"),
        InlineKeyboardButton(text="Телефон", callback_data="adm_bio_edit:phone"),
    )
    builder.row(
        InlineKeyboardButton(text="Instagram", callback_data="adm_bio_edit:instagram"),
        InlineKeyboardButton(text="Фото профілю", callback_data="adm_bio_photo"),
    )
    builder.row(
        InlineKeyboardButton(text="Офіс / Адреса", callback_data="adm_bio_edit:office_address"),
        InlineKeyboardButton(text="Підтримка", callback_data="adm_bio_edit:support_contact"),
    )
    builder.row(InlineKeyboardButton(text="← До адмін-меню", callback_data="adm:menu"))
    return builder.as_markup()
