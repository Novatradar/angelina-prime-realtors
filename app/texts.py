from __future__ import annotations

import html
from typing import Any
from urllib.parse import quote

DEAL_LABELS = {
    "sale": "Продаж",
    "rent": "Оренда",
}

PROPERTY_TYPE_LABELS = {
    "apartment": "Квартира",
    "house": "Будинок",
    "office": "Офіс",
    "parking": "Паркінг",
    "storage": "Комора",
}

PROPERTY_TYPE_PLURAL = {
    "apartment": "Квартири",
    "house": "Будинки",
    "office": "Офіси",
    "parking": "Паркінг",
    "storage": "Комори",
}

PROPERTY_TYPE_ICONS = {
    "apartment": "🏙",
    "house": "🏛",
    "office": "💼",
    "parking": "🚘",
    "storage": "🔐",
}

STATUS_LABELS = {
    "active": "Активний",
    "sold": "Продано",
    "rented": "Орендовано",
}


def format_number(value: int | float) -> str:
    if isinstance(value, float) and not value.is_integer():
        return f"{value:,.1f}".replace(",", " ")
    return f"{int(round(value)):,}".replace(",", " ")


def format_usd(amount: int) -> str:
    return f"${format_number(amount)}"


def format_uah(amount: int) -> str:
    return f"{format_number(amount)} ₴"


def escape_html(text: str | None) -> str:
    return html.escape(text or "", quote=False)


def format_property_caption(
    prop: dict[str, Any],
    include_description: bool = True,
    profile: dict[str, str] | None = None,
) -> str:
    deal = DEAL_LABELS.get(prop["deal_type"], prop["deal_type"])
    ptype = PROPERTY_TYPE_LABELS.get(prop["property_type"], prop["property_type"])
    icon = PROPERTY_TYPE_ICONS.get(prop["property_type"], "✦")
    title = escape_html(prop["title"])
    state_name = escape_html(prop.get("state_name", ""))
    city_name = escape_html(prop.get("city_name", ""))
    area_name = escape_html(prop.get("area_name", ""))
    location = ", ".join(p for p in [city_name, area_name] if p)
    if state_name:
        location = f"{location} ({state_name})" if location else state_name

    price_suffix = " / міс." if prop["deal_type"] == "rent" else ""
    usd_str = format_usd(prop["price_usd"]) + price_suffix
    uah_str = format_uah(prop["price_uah"]) + price_suffix
    views_count = int(prop.get("views_count") or 0)

    lines = [
        f"<b>{title}</b>",
        f"<code>#{prop.get('id', '—')}</code>  •  <i>{deal} • {ptype}</i>",
        "",
        f"<b>Локація:</b> {location}",
    ]
    if prop.get("address"):
        lines.append(f"<b>Вулиця та адреса:</b> {escape_html(prop['address'])}")
    lines.append(f"<b>Площа:</b> {format_number(prop['area_sqm'])} м²")
    if prop.get("rooms"):
        lines.append(f"<b>Кімнат:</b> {escape_html(str(prop['rooms']))}")
    if prop.get("floor"):
        lines.append(f"<b>Поверх:</b> {escape_html(str(prop['floor']))}")

    amenities: list[str] = []
    if prop.get("has_generator"):
        amenities.append("<b>Генератор:</b> ✅")
    if prop.get("has_inverter"):
        amenities.append("<b>Інвертор:</b> ✅")
    if prop.get("has_pool"):
        amenities.append("<b>Басейн:</b> ✅")
    if prop.get("pet_friendly"):
        amenities.append("<b>З тваринами:</b> ✅")
    if prop.get("has_security"):
        amenities.append("<b>Охорона:</b> ✅")
    if amenities:
        lines.extend(["", *amenities])

    lines.extend(
        [
            "",
            f"<b>Вартість:</b> <b>{usd_str}</b>  |  {uah_str}",
            f"<b>Переглядів:</b> {views_count}",
        ]
    )

    if prop.get("status") != "active":
        status_label = STATUS_LABELS.get(prop.get("status", ""), prop.get("status", ""))
        lines.append(f"<b>Статус:</b> {status_label}")

    if include_description and prop.get("description"):
        lines.extend(["", escape_html(prop["description"])])

    tg_contact = prop.get("contact_telegram") or (profile.get("telegram_handle") if profile else None)
    phone_contact = prop.get("contact_phone") or (profile.get("phone") if profile else None)
    office_contact = profile.get("office_address") if profile else None
    contact_parts = [escape_html(p) for p in [tg_contact, phone_contact, office_contact] if p]
    if contact_parts:
        lines.extend(["", f"<b>Контакт / Підтримка:</b> {' • '.join(contact_parts)}"])

    lines.extend(["", "<i>Angelina • PrimeRealtors</i>"])
    return "\n".join(lines)


def format_bio_text(profile: dict[str, str]) -> str:
    brand = escape_html(profile.get("brand_name", "Angelina • PrimeRealtors"))
    tagline = escape_html(profile.get("tagline", ""))
    bio = escape_html(profile.get("bio_text", ""))
    exp = escape_html(profile.get("experience_years", ""))
    deals = escape_html(profile.get("deals_highlight", ""))
    tg = escape_html(profile.get("telegram_handle", ""))
    phone = escape_html(profile.get("phone", ""))
    instagram = escape_html(profile.get("instagram", ""))
    office = escape_html(profile.get("office_address", ""))
    support = escape_html(profile.get("support_contact", ""))
    channel_members = escape_html(profile.get("channel_members_count", "0"))

    lines = [f"<b>{brand}</b>"]
    if tagline:
        lines.append(f"<i>{tagline}</i>")
    if bio:
        lines.extend(["", bio])
    if exp or deals:
        lines.append("")
        if exp:
            lines.append(f"<b>Досвід:</b> {exp}")
        if deals:
            lines.append(f"<b>Фокус:</b> {deals}")
    if channel_members and channel_members != "0":
        lines.append(f"<b>Підписників каналу:</b> {channel_members}")

    contacts = []
    if tg:
        contacts.append(f"Telegram: {tg}")
    if phone:
        contacts.append(f"Телефон: {phone}")
    if instagram:
        contacts.append(f"Instagram: {instagram}")
    if office:
        contacts.append(f"Офіс / Адреса: {office}")
    if support:
        contacts.append(f"Підтримка: {support}")
    if contacts:
        lines.extend(["", "<b>Контакти та підтримка</b>", *contacts])

    return "\n".join(lines)


def build_share_url(
    prop: dict[str, Any],
    *,
    bot_username: str | None = None,
    public_url: str | None = None,
) -> str:
    if bot_username:
        target = f"https://t.me/{bot_username.lstrip('@')}?start=prop_{prop['id']}"
    elif public_url and public_url.startswith("https://"):
        target = f"{public_url.rstrip('/')}/property/{prop['id']}"
    else:
        target = f"{(public_url or 'https://t.me').rstrip('/')}/property/{prop['id']}"

    suffix = " / міс." if prop.get("deal_type") == "rent" else ""
    location = ", ".join(p for p in [prop.get("city_name", ""), prop.get("area_name", "")] if p)
    summary = (
        f"{prop['title']} (#{prop['id']}) — "
        f"{format_usd(prop['price_usd'])}{suffix} | {format_uah(prop['price_uah'])}{suffix}"
    )
    if location:
        summary += f" • {location}"
    return f"https://t.me/share/url?url={quote(target, safe='')}&text={quote(summary, safe='')}"
