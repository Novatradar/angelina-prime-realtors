from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from app.bot.helpers import broadcast_new_property, refresh_channel_member_count, send_property_message
from app.bot.keyboards import (
    admin_bio_keyboard,
    admin_cancel_keyboard,
    admin_delete_confirm_keyboard,
    admin_menu_keyboard,
    admin_photos_keyboard,
    admin_properties_list_keyboard,
    admin_property_manage_keyboard,
    admin_publish_keyboard,
    admin_skip_keyboard,
    admin_uah_auto_keyboard,
    admin_yes_no_keyboard,
    deal_type_keyboard,
    location_list_keyboard,
    property_type_keyboard,
)
from app.config import Settings
from app.database import Database
from app.exchange import fetch_live_usd_uah_rate
from app.texts import (
    DEAL_LABELS,
    PROPERTY_TYPE_LABELS,
    escape_html,
    format_bio_text,
    format_number,
    format_property_caption,
    format_uah,
    format_usd,
)

router = Router()

BIO_FIELD_PROMPTS = {
    "brand_name": "Введіть нову назву бренду або ваше ім'я (наприклад: <b>Angelina • PrimeRealtors</b>):",
    "tagline": "Введіть новий короткий слоган (наприклад: <i>Елітна нерухомість • Приватна колекція</i>):",
    "bio_text": "Надішліть новий основний текст вашого Біо:",
    "experience_years": "Введіть текст про ваш досвід (наприклад: <b>7+ років у преміум-сегменті</b>):",
    "deals_highlight": "Введіть ваш фокус або досягнення (наприклад: <b>Закриті угоди, пентхауси, приватні резиденції</b>):",
    "telegram_handle": "Введіть ваш Telegram @username для зв'язку (наприклад: <b>@AngelinaPrime</b>):",
    "phone": "Введіть номер телефону для клієнтів (наприклад: <b>+380 67 000 00 00</b>):",
    "instagram": "Введіть ваш Instagram (наприклад: <b>@angelina.primerealtors</b>):",
    "office_address": "Введіть контактну адресу офісу або локацію зустрічей (наприклад: <b>Київ, вул. Інститутська, 18А</b>):",
    "support_contact": "Введіть графік або контакт служби підтримки (наприклад: <b>@PrimeRealtors • Щодня 09:00–21:00</b>):",
}


class AddPropertyFSM(StatesGroup):
    deal_type = State()
    property_type = State()
    state_pick = State()
    state_new = State()
    city_pick = State()
    city_new = State()
    area_pick = State()
    area_new = State()
    address = State()
    area_sqm = State()
    rooms = State()
    floor = State()
    has_generator = State()
    has_inverter = State()
    pet_friendly = State()
    has_security = State()
    has_pool = State()
    price_usd = State()
    price_uah = State()
    title = State()
    description = State()
    contact_telegram = State()
    contact_phone = State()
    photos = State()
    confirm = State()


class EditPriceFSM(StatesGroup):
    price_usd = State()
    price_uah = State()


class EditBioFSM(StatesGroup):
    field_value = State()
    portrait_photo = State()


class EditRateFSM(StatesGroup):
    rate_value = State()


def _is_admin(user_id: int | None, settings: Settings) -> bool:
    return bool(user_id and user_id in settings.admin_ids)


def _parse_positive_float(raw: str) -> float | None:
    cleaned = raw.replace(" ", "").replace(",", ".").strip()
    try:
        val = float(cleaned)
        return val if val > 0 else None
    except ValueError:
        return None


def _parse_positive_int(raw: str) -> int | None:
    digits = "".join(ch for ch in raw if ch.isdigit())
    if not digits:
        return None
    val = int(digits)
    return val if val > 0 else None


async def _download_telegram_photo(bot: Bot, file_id: str, uploads_dir: Path, prefix: str = "prop") -> str:
    uploads_dir.mkdir(parents=True, exist_ok=True)
    tg_file = await bot.get_file(file_id)
    ext = Path(tg_file.file_path or "photo.jpg").suffix or ".jpg"
    filename = f"{prefix}_{uuid.uuid4().hex[:12]}{ext}"
    dest = uploads_dir / filename
    await bot.download_file(tg_file.file_path, destination=dest)
    return filename


async def _show_admin_menu(target: Message | CallbackQuery, *, edit: bool = False) -> None:
    text = (
        "⚙️ <b>Кабінет Ангеліни • PrimeRealtors</b>\n\n"
        "Керуйте вашою приватною колекцією об'єктів, цінами, біографією та курсом валют прямо з телефону."
    )
    kb = admin_menu_keyboard()
    if isinstance(target, CallbackQuery) and target.message:
        if edit:
            try:
                await target.message.edit_text(text, parse_mode="HTML", reply_markup=kb)
                return
            except Exception:
                pass
        await target.message.answer(text, parse_mode="HTML", reply_markup=kb)
    elif isinstance(target, Message):
        await target.answer(text, parse_mode="HTML", reply_markup=kb)


@router.message(Command("admin"))
async def cmd_admin(message: Message, state: FSMContext, settings: Settings) -> None:
    uid = message.from_user.id if message.from_user else None
    if not _is_admin(uid, settings):
        await message.answer(
            "⛔ Доступ до кабінету адміністратора обмежено.\n"
            f"Ваш Telegram ID: <code>{uid or 0}</code> (перевірте налаштування <code>ADMIN_TELEGRAM_IDS</code>).",
            parse_mode="HTML",
        )
        return
    await state.clear()
    await _show_admin_menu(message)


@router.callback_query(F.data == "adm:menu")
async def cb_admin_menu(callback: CallbackQuery, state: FSMContext, settings: Settings) -> None:
    if not _is_admin(callback.from_user.id, settings):
        await callback.answer("Немає доступу", show_alert=True)
        return
    await state.clear()
    await _show_admin_menu(callback, edit=True)
    await callback.answer()


@router.callback_query(F.data == "adm:cancel")
async def cb_admin_cancel(callback: CallbackQuery, state: FSMContext, settings: Settings) -> None:
    if not _is_admin(callback.from_user.id, settings):
        await callback.answer("Немає доступу", show_alert=True)
        return
    await state.clear()
    await _show_admin_menu(callback, edit=True)
    await callback.answer("Дію скасовано")


# ---------- Add Property Wizard ----------


@router.callback_query(F.data == "adm:add")
async def cb_adm_add(callback: CallbackQuery, state: FSMContext, settings: Settings) -> None:
    if not _is_admin(callback.from_user.id, settings):
        await callback.answer("Немає доступу", show_alert=True)
        return
    await state.clear()
    await state.set_state(AddPropertyFSM.deal_type)
    if callback.message:
        await callback.message.edit_text(
            "➕ <b>Новий об'єкт — Крок 1</b>\n\nОберіть тип угоди:",
            parse_mode="HTML",
            reply_markup=deal_type_keyboard("adm_deal"),
        )
    await callback.answer()


@router.callback_query(AddPropertyFSM.deal_type, F.data.startswith("adm_deal:"))
async def adm_deal_picked(callback: CallbackQuery, state: FSMContext) -> None:
    deal = callback.data.split(":", 1)[1]
    await state.update_data(deal_type=deal)
    await state.set_state(AddPropertyFSM.property_type)
    if callback.message:
        await callback.message.edit_text(
            f"➕ <b>Новий об'єкт — Крок 2</b>\nУгода: <b>{DEAL_LABELS[deal]}</b>\n\nОберіть категорію нерухомості:",
            parse_mode="HTML",
            reply_markup=property_type_keyboard("adm_ptype", include_all=False, back_cb="adm:add"),
        )
    await callback.answer()


@router.callback_query(AddPropertyFSM.property_type, F.data.startswith("adm_ptype:"))
async def adm_ptype_picked(callback: CallbackQuery, state: FSMContext, db: Database) -> None:
    ptype = callback.data.split(":", 1)[1]
    await state.update_data(property_type=ptype)
    await state.set_state(AddPropertyFSM.state_pick)
    states = await db.list_states()
    kb = location_list_keyboard(
        states,
        prefix="adm_state",
        back_cb="adm:add",
        add_cb="adm_loc_new:state",
        add_label="➕ Додати нову область",
    )
    if callback.message:
        await callback.message.edit_text(
            f"➕ <b>Новий об'єкт — Крок 3</b>\nКатегорія: <b>{PROPERTY_TYPE_LABELS[ptype]}</b>\n\nОберіть область:",
            parse_mode="HTML",
            reply_markup=kb,
        )
    await callback.answer()


@router.callback_query(AddPropertyFSM.state_pick, F.data == "adm_loc_new:state")
async def adm_new_state_prompt(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AddPropertyFSM.state_new)
    if callback.message:
        await callback.message.edit_text(
            "Введіть назву нової області (наприклад: <b>Дніпропетровська область</b>):",
            parse_mode="HTML",
            reply_markup=admin_cancel_keyboard(),
        )
    await callback.answer()


@router.message(AddPropertyFSM.state_new)
async def adm_new_state_saved(message: Message, state: FSMContext, db: Database) -> None:
    name = (message.text or "").strip()
    if len(name) < 2:
        await message.answer("Будь ласка, введіть коректну назву області.")
        return
    state_id = await db.get_or_create_state(name)
    await state.update_data(state_id=state_id, state_name=name)
    await _prompt_city_pick(message, state, db, state_id)


@router.callback_query(AddPropertyFSM.state_pick, F.data.startswith("adm_state:"))
async def adm_state_picked(callback: CallbackQuery, state: FSMContext, db: Database) -> None:
    state_id = int(callback.data.split(":", 1)[1])
    await state.update_data(state_id=state_id)
    await _prompt_city_pick(callback, state, db, state_id)
    await callback.answer()


async def _prompt_city_pick(target: Message | CallbackQuery, state: FSMContext, db: Database, state_id: int) -> None:
    await state.set_state(AddPropertyFSM.city_pick)
    cities = await db.list_cities(state_id)
    kb = location_list_keyboard(
        cities,
        prefix="adm_city",
        back_cb="adm:add",
        add_cb="adm_loc_new:city",
        add_label="➕ Додати нове місто",
    )
    text = "➕ <b>Новий об'єкт — Крок 4</b>\n\nОберіть місто:"
    if isinstance(target, CallbackQuery) and target.message:
        await target.message.edit_text(text, parse_mode="HTML", reply_markup=kb)
    elif isinstance(target, Message):
        await target.answer(text, parse_mode="HTML", reply_markup=kb)


@router.callback_query(AddPropertyFSM.city_pick, F.data == "adm_loc_new:city")
async def adm_new_city_prompt(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AddPropertyFSM.city_new)
    if callback.message:
        await callback.message.edit_text(
            "Введіть назву нового міста (наприклад: <b>Київ</b> або <b>Козин</b>):",
            parse_mode="HTML",
            reply_markup=admin_cancel_keyboard(),
        )
    await callback.answer()


@router.message(AddPropertyFSM.city_new)
async def adm_new_city_saved(message: Message, state: FSMContext, db: Database) -> None:
    name = (message.text or "").strip()
    if len(name) < 2:
        await message.answer("Будь ласка, введіть коректну назву міста.")
        return
    data = await state.get_data()
    city_id = await db.get_or_create_city(int(data["state_id"]), name)
    await state.update_data(city_id=city_id)
    await _prompt_area_pick(message, state, db, city_id)


@router.callback_query(AddPropertyFSM.city_pick, F.data.startswith("adm_city:"))
async def adm_city_picked(callback: CallbackQuery, state: FSMContext, db: Database) -> None:
    city_id = int(callback.data.split(":", 1)[1])
    await state.update_data(city_id=city_id)
    await _prompt_area_pick(callback, state, db, city_id)
    await callback.answer()


async def _prompt_area_pick(target: Message | CallbackQuery, state: FSMContext, db: Database, city_id: int) -> None:
    await state.set_state(AddPropertyFSM.area_pick)
    areas = await db.list_areas(city_id)
    kb = location_list_keyboard(
        areas,
        prefix="adm_area",
        back_cb="adm:add",
        add_cb="adm_loc_new:area",
        add_label="➕ Додати новий район / локацію",
    )
    text = "➕ <b>Новий об'єкт — Крок 5</b>\n\nОберіть район або мікрорайон:"
    if isinstance(target, CallbackQuery) and target.message:
        await target.message.edit_text(text, parse_mode="HTML", reply_markup=kb)
    elif isinstance(target, Message):
        await target.answer(text, parse_mode="HTML", reply_markup=kb)


@router.callback_query(AddPropertyFSM.area_pick, F.data == "adm_loc_new:area")
async def adm_new_area_prompt(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AddPropertyFSM.area_new)
    if callback.message:
        await callback.message.edit_text(
            "Введіть назву нового району (наприклад: <b>Липки</b> або <b>Конча-Заспа</b>):",
            parse_mode="HTML",
            reply_markup=admin_cancel_keyboard(),
        )
    await callback.answer()


@router.message(AddPropertyFSM.area_new)
async def adm_new_area_saved(message: Message, state: FSMContext, db: Database) -> None:
    name = (message.text or "").strip()
    if len(name) < 2:
        await message.answer("Будь ласка, введіть коректну назву району.")
        return
    data = await state.get_data()
    area_id = await db.get_or_create_area(int(data["city_id"]), name)
    await state.update_data(area_id=area_id)
    await _prompt_address(message, state)


@router.callback_query(AddPropertyFSM.area_pick, F.data.startswith("adm_area:"))
async def adm_area_picked(callback: CallbackQuery, state: FSMContext) -> None:
    area_id = int(callback.data.split(":", 1)[1])
    await state.update_data(area_id=area_id)
    await _prompt_address(callback, state)
    await callback.answer()


async def _prompt_address(target: Message | CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AddPropertyFSM.address)
    text = (
        "➕ <b>Крок 5.1 — Контактна адреса / ЖК</b>\n\n"
        "Введіть вулицю, номер будинку або назву ЖК (наприклад: <i>вул. Інститутська, 18 / ЖК PecherSKY</i>) "
        "або натисніть «Пропустити»:"
    )
    kb = admin_skip_keyboard("adm_skip:address")
    if isinstance(target, CallbackQuery) and target.message:
        await target.message.edit_text(text, parse_mode="HTML", reply_markup=kb)
    elif isinstance(target, Message):
        await target.answer(text, parse_mode="HTML", reply_markup=kb)


@router.callback_query(AddPropertyFSM.address, F.data == "adm_skip:address")
async def adm_skip_address(callback: CallbackQuery, state: FSMContext) -> None:
    await state.update_data(address=None)
    await _prompt_area_sqm(callback, state)
    await callback.answer()


@router.message(AddPropertyFSM.address)
async def adm_address_entered(message: Message, state: FSMContext) -> None:
    await state.update_data(address=(message.text or "").strip() or None)
    await _prompt_area_sqm(message, state)


async def _prompt_area_sqm(target: Message | CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AddPropertyFSM.area_sqm)
    text = "➕ <b>Крок 6 — Площа</b>\n\nВведіть загальну площу в <b>м²</b> (наприклад: <code>148</code> або <code>215.5</code>):"
    if isinstance(target, CallbackQuery) and target.message:
        await target.message.edit_text(text, parse_mode="HTML", reply_markup=admin_cancel_keyboard())
    elif isinstance(target, Message):
        await target.answer(text, parse_mode="HTML", reply_markup=admin_cancel_keyboard())


@router.message(AddPropertyFSM.area_sqm)
async def adm_area_sqm_entered(message: Message, state: FSMContext) -> None:
    val = _parse_positive_float(message.text or "")
    if val is None:
        await message.answer("Введіть число більше нуля, наприклад <code>120</code>.", parse_mode="HTML")
        return
    await state.update_data(area_sqm=val)
    data = await state.get_data()
    if data.get("property_type") in {"parking", "storage"}:
        await state.update_data(rooms=None, floor=None)
        await _prompt_price_usd(message, state)
        return

    await state.set_state(AddPropertyFSM.rooms)
    await message.answer(
        "➕ <b>Крок 7 — Кількість кімнат</b>\n\nВведіть кількість кімнат (наприклад: <code>3</code> або <code>4 (пентхаус)</code>) або натисніть «Пропустити»:",
        parse_mode="HTML",
        reply_markup=admin_skip_keyboard("adm_skip:rooms"),
    )


@router.callback_query(AddPropertyFSM.rooms, F.data == "adm_skip:rooms")
async def adm_skip_rooms(callback: CallbackQuery, state: FSMContext) -> None:
    await state.update_data(rooms=None)
    await state.set_state(AddPropertyFSM.floor)
    if callback.message:
        await callback.message.edit_text(
            "➕ <b>Крок 8 — Поверх / Поверховість</b>\n\nВведіть поверх (наприклад: <code>18 / 24</code> або <code>2 поверхи</code>) або пропустіть:",
            parse_mode="HTML",
            reply_markup=admin_skip_keyboard("adm_skip:floor"),
        )
    await callback.answer()


@router.message(AddPropertyFSM.rooms)
async def adm_rooms_entered(message: Message, state: FSMContext) -> None:
    await state.update_data(rooms=(message.text or "").strip())
    await state.set_state(AddPropertyFSM.floor)
    await message.answer(
        "➕ <b>Крок 8 — Поверх / Поверховість</b>\n\nВведіть поверх (наприклад: <code>18 / 24</code>) або пропустіть:",
        parse_mode="HTML",
        reply_markup=admin_skip_keyboard("adm_skip:floor"),
    )


@router.callback_query(AddPropertyFSM.floor, F.data == "adm_skip:floor")
async def adm_skip_floor(callback: CallbackQuery, state: FSMContext) -> None:
    await state.update_data(floor=None)
    await _prompt_power_backup(callback, state)
    await callback.answer()


@router.message(AddPropertyFSM.floor)
async def adm_floor_entered(message: Message, state: FSMContext) -> None:
    await state.update_data(floor=(message.text or "").strip())
    await _prompt_power_backup(message, state)


async def _prompt_power_backup(target: Message | CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    ptype = data.get("property_type")
    if ptype in {"house", "office"}:
        await state.set_state(AddPropertyFSM.has_generator)
        text = "⚡ <b>Чи є генератор?</b>"
        kb = admin_yes_no_keyboard("adm_gen")
    elif ptype == "apartment":
        await state.set_state(AddPropertyFSM.has_inverter)
        text = "🔋 <b>Чи є інвертор у квартирі?</b>"
        kb = admin_yes_no_keyboard("adm_inv")
    else:
        await _prompt_pet_friendly(target, state)
        return
    if isinstance(target, CallbackQuery) and target.message:
        await target.message.edit_text(text, parse_mode="HTML", reply_markup=kb)
    elif isinstance(target, Message):
        await target.answer(text, parse_mode="HTML", reply_markup=kb)


def _parse_tri(val: str) -> bool | None:
    if val == "yes":
        return True
    if val == "no":
        return False
    return None


@router.callback_query(AddPropertyFSM.has_generator, F.data.startswith("adm_gen:"))
async def adm_gen_picked(callback: CallbackQuery, state: FSMContext) -> None:
    await state.update_data(has_generator=_parse_tri(callback.data.split(":", 1)[1]))
    await _prompt_pet_friendly(callback, state)
    await callback.answer()


@router.callback_query(AddPropertyFSM.has_inverter, F.data.startswith("adm_inv:"))
async def adm_inv_picked(callback: CallbackQuery, state: FSMContext) -> None:
    await state.update_data(has_inverter=_parse_tri(callback.data.split(":", 1)[1]))
    await _prompt_pet_friendly(callback, state)
    await callback.answer()


async def _prompt_pet_friendly(target: Message | CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AddPropertyFSM.pet_friendly)
    text = "🐾 <b>Чи дозволено з тваринами (Pet-friendly)?</b>"
    kb = admin_yes_no_keyboard("adm_pet")
    if isinstance(target, CallbackQuery) and target.message:
        await target.message.edit_text(text, parse_mode="HTML", reply_markup=kb)
    elif isinstance(target, Message):
        await target.answer(text, parse_mode="HTML", reply_markup=kb)


@router.callback_query(AddPropertyFSM.pet_friendly, F.data.startswith("adm_pet:"))
async def adm_pet_picked(callback: CallbackQuery, state: FSMContext) -> None:
    await state.update_data(pet_friendly=_parse_tri(callback.data.split(":", 1)[1]))
    await state.set_state(AddPropertyFSM.has_security)
    if callback.message:
        await callback.message.edit_text(
            "🛡 <b>Чи є охорона / закрита територія?</b>",
            parse_mode="HTML",
            reply_markup=admin_yes_no_keyboard("adm_sec"),
        )
    await callback.answer()


@router.callback_query(AddPropertyFSM.has_security, F.data.startswith("adm_sec:"))
async def adm_sec_picked(callback: CallbackQuery, state: FSMContext) -> None:
    await state.update_data(has_security=_parse_tri(callback.data.split(":", 1)[1]))
    await state.set_state(AddPropertyFSM.has_pool)
    if callback.message:
        await callback.message.edit_text(
            "🏊 <b>Чи є басейн на території / у комплексі?</b>",
            parse_mode="HTML",
            reply_markup=admin_yes_no_keyboard("adm_pool"),
        )
    await callback.answer()


@router.callback_query(AddPropertyFSM.has_pool, F.data.startswith("adm_pool:"))
async def adm_pool_picked(callback: CallbackQuery, state: FSMContext) -> None:
    await state.update_data(has_pool=_parse_tri(callback.data.split(":", 1)[1]))
    await _prompt_price_usd(callback, state)
    await callback.answer()


async def _prompt_price_usd(target: Message | CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AddPropertyFSM.price_usd)
    data = await state.get_data()
    if data.get("deal_type") == "rent":
        text = (
            "➕ <b>Орендна плата в USD ($ / місяць)</b>\n\n"
            "Введіть вартість оренди за місяць у <b>доларах ($)</b> (лише число, наприклад: <code>3500</code>):"
        )
    else:
        text = (
            "➕ <b>Ціна в USD ($)</b>\n\n"
            "Введіть вартість у <b>доларах ($)</b> (лише число, наприклад: <code>480000</code>):"
        )
    kb = admin_cancel_keyboard()
    if isinstance(target, CallbackQuery) and target.message:
        await target.message.edit_text(text, parse_mode="HTML", reply_markup=kb)
    elif isinstance(target, Message):
        await target.answer(text, parse_mode="HTML", reply_markup=kb)


@router.message(AddPropertyFSM.price_usd)
async def adm_price_usd_entered(message: Message, state: FSMContext, db: Database, settings: Settings) -> None:
    usd = _parse_positive_int(message.text or "")
    if usd is None:
        await message.answer("Будь ласка, введіть коректну суму в USD (ціле число, наприклад <code>350000</code>).", parse_mode="HTML")
        return
    rate, source = await fetch_live_usd_uah_rate(db, settings)
    suggested_uah = int(round(usd * rate / 100.0) * 100)
    await state.update_data(price_usd=usd)
    await state.set_state(AddPropertyFSM.price_uah)
    await message.answer(
        f"➕ <b>Крок 10 — Ціна в UAH</b>\n\n"
        f"Ціна в USD: <b>{format_usd(usd)}</b>\n"
        f"Введіть точну вартість у <b>гривнях (₴)</b> або натисніть кнопку авторозрахунку (курс <b>{rate:.2f} ₴</b> • {source}):",
        parse_mode="HTML",
        reply_markup=admin_uah_auto_keyboard(suggested_uah),
    )


@router.callback_query(AddPropertyFSM.price_uah, F.data.startswith("adm_uah_auto:"))
async def adm_price_uah_auto(callback: CallbackQuery, state: FSMContext) -> None:
    uah = int(callback.data.split(":", 1)[1])
    await state.update_data(price_uah=uah)
    await state.set_state(AddPropertyFSM.title)
    if callback.message:
        await callback.message.edit_text(
            f"➕ <b>Крок 11 — Заголовок об'єкта</b>\n"
            f"Ціна: <b>{format_uah(uah)}</b>\n\n"
            "Введіть ефектний заголовок (наприклад: <i>Видовий пентхаус з терасою на Липках</i>):",
            parse_mode="HTML",
            reply_markup=admin_cancel_keyboard(),
        )
    await callback.answer()


@router.message(AddPropertyFSM.price_uah)
async def adm_price_uah_entered(message: Message, state: FSMContext) -> None:
    uah = _parse_positive_int(message.text or "")
    if uah is None:
        await message.answer("Введіть суму в гривнях цілим числом або скористайтеся кнопкою «Авто».")
        return
    await state.update_data(price_uah=uah)
    await state.set_state(AddPropertyFSM.title)
    await message.answer(
        "➕ <b>Крок 11 — Заголовок об'єкта</b>\n\n"
        "Введіть короткий преміальний заголовок (наприклад: <i>Авторський пентхаус у PecherSKY</i>):",
        parse_mode="HTML",
        reply_markup=admin_cancel_keyboard(),
    )


@router.message(AddPropertyFSM.title)
async def adm_title_entered(message: Message, state: FSMContext) -> None:
    title = (message.text or "").strip()
    if len(title) < 3:
        await message.answer("Заголовок має містити щонайменше 3 символи.")
        return
    await state.update_data(title=title)
    await state.set_state(AddPropertyFSM.description)
    await message.answer(
        "➕ <b>Крок 12 — Опис об'єкта</b>\n\n"
        "Напишіть детальний опис: планування, матеріали, вид з вікон, інфраструктура, переваги:",
        parse_mode="HTML",
        reply_markup=admin_cancel_keyboard(),
    )


@router.message(AddPropertyFSM.description)
async def adm_description_entered(message: Message, state: FSMContext) -> None:
    desc = (message.text or "").strip()
    if len(desc) < 5:
        await message.answer("Будь ласка, додайте короткий опис об'єкта.")
        return
    await state.update_data(description=desc)
    await state.set_state(AddPropertyFSM.contact_telegram)
    await message.answer(
        "➕ <b>Крок 13 — Контактний Telegram для об'єкта (необов'язково)</b>\n\n"
        "Введіть Telegram <code>@username</code> (наприклад, ваш або іншого агента для цього об'єкта) "
        "або натисніть «Пропустити», щоб використати контакт з профілю:",
        parse_mode="HTML",
        reply_markup=admin_skip_keyboard("adm_skip:contact_tg"),
    )


@router.callback_query(AddPropertyFSM.contact_telegram, F.data == "adm_skip:contact_tg")
async def adm_skip_contact_tg(callback: CallbackQuery, state: FSMContext) -> None:
    await state.update_data(contact_telegram=None)
    await state.set_state(AddPropertyFSM.contact_phone)
    if callback.message:
        await callback.message.edit_text(
            "➕ <b>Крок 14 — Контактний телефон для об'єкта (необов'язково)</b>\n\n"
            "Введіть номер телефону для цього об'єкта або натисніть «Пропустити»:",
            parse_mode="HTML",
            reply_markup=admin_skip_keyboard("adm_skip:contact_phone"),
        )
    await callback.answer()


@router.message(AddPropertyFSM.contact_telegram)
async def adm_contact_tg_entered(message: Message, state: FSMContext) -> None:
    raw = (message.text or "").strip()
    handle = raw if raw.startswith("@") or not raw else f"@{raw}"
    await state.update_data(contact_telegram=handle or None)
    await state.set_state(AddPropertyFSM.contact_phone)
    await message.answer(
        "➕ <b>Крок 14 — Контактний телефон для об'єкта (необов'язково)</b>\n\n"
        "Введіть номер телефону для цього об'єкта або натисніть «Пропустити»:",
        parse_mode="HTML",
        reply_markup=admin_skip_keyboard("adm_skip:contact_phone"),
    )


@router.callback_query(AddPropertyFSM.contact_phone, F.data == "adm_skip:contact_phone")
async def adm_skip_contact_phone(callback: CallbackQuery, state: FSMContext) -> None:
    await state.update_data(contact_phone=None, media=[])
    await state.set_state(AddPropertyFSM.photos)
    if callback.message:
        await callback.message.edit_text(
            "➕ <b>Крок 15 — Фотографії</b>\n\n"
            "Надішліть від 1 до 10 фото об'єкта (можна альбомом або по черзі).\n"
            "Коли всі фото завантажаться, натисніть <b>«✅ Готово»</b>:",
            parse_mode="HTML",
            reply_markup=admin_photos_keyboard(0),
        )
    await callback.answer()


@router.message(AddPropertyFSM.contact_phone)
async def adm_contact_phone_entered(message: Message, state: FSMContext) -> None:
    await state.update_data(contact_phone=(message.text or "").strip() or None, media=[])
    await state.set_state(AddPropertyFSM.photos)
    await message.answer(
        "➕ <b>Крок 15 — Фотографії</b>\n\n"
        "Надішліть від 1 до 10 фото об'єкта (можна альбомом або по черзі).\n"
        "Коли всі фото завантажаться, натисніть <b>«✅ Готово»</b>:",
        parse_mode="HTML",
        reply_markup=admin_photos_keyboard(0),
    )


@router.message(AddPropertyFSM.photos, F.photo)
async def adm_photo_uploaded(message: Message, state: FSMContext, settings: Settings) -> None:
    data = await state.get_data()
    media: list[dict[str, Any]] = list(data.get("media") or [])
    if len(media) >= 10:
        await message.answer("Досягнуто максимум — 10 фото. Натисніть «✅ Готово».", reply_markup=admin_photos_keyboard(len(media)))
        return

    photo = message.photo[-1]
    filename = await _download_telegram_photo(message.bot, photo.file_id, settings.uploads_dir, prefix="prop")
    media.append({"file_path": filename, "telegram_file_id": photo.file_id})
    await state.update_data(media=media)
    await message.answer(
        f"📸 Додано фото ({len(media)} / 10). Надішліть ще або натисніть <b>«✅ Готово»</b>:",
        parse_mode="HTML",
        reply_markup=admin_photos_keyboard(len(media)),
    )


@router.message(AddPropertyFSM.photos)
async def adm_photo_non_photo(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    count = len(data.get("media") or [])
    await message.answer(
        "Будь ласка, надішліть фотографію або натисніть кнопку нижче.",
        reply_markup=admin_photos_keyboard(count),
    )


@router.callback_query(AddPropertyFSM.photos, F.data == "adm_photos:done")
async def adm_photos_done(callback: CallbackQuery, state: FSMContext, db: Database, settings: Settings) -> None:
    data = await state.get_data()
    loc = await db.get_location_names(int(data["state_id"]), int(data["city_id"]), int(data["area_id"]))
    preview_prop = {
        "id": "NEW",
        "deal_type": data["deal_type"],
        "property_type": data["property_type"],
        "state_name": loc["state_name"],
        "city_name": loc["city_name"],
        "area_name": loc["area_name"],
        "address": data.get("address"),
        "title": data["title"],
        "description": data["description"],
        "area_sqm": data["area_sqm"],
        "rooms": data.get("rooms"),
        "floor": data.get("floor"),
        "price_usd": data["price_usd"],
        "price_uah": data["price_uah"],
        "contact_telegram": data.get("contact_telegram"),
        "contact_phone": data.get("contact_phone"),
        "has_generator": data.get("has_generator"),
        "has_inverter": data.get("has_inverter"),
        "pet_friendly": data.get("pet_friendly"),
        "has_security": data.get("has_security"),
        "has_pool": data.get("has_pool"),
        "views_count": 0,
        "status": "active",
        "media": data.get("media") or [],
    }
    post_to_channel = bool(settings.channel_id)
    notify_vip = True
    await state.update_data(post_to_channel=post_to_channel, notify_vip=notify_vip)
    await state.set_state(AddPropertyFSM.confirm)

    profile = await db.get_profile()
    caption = format_property_caption(preview_prop, profile=profile)
    kb = admin_publish_keyboard(post_to_channel, notify_vip, bool(settings.channel_id))
    if callback.message:
        await callback.message.answer(
            f"🔎 <b>Попередній перегляд перед публікацією:</b>\n\n{caption}",
            parse_mode="HTML",
            reply_markup=kb,
        )
    await callback.answer()


@router.callback_query(AddPropertyFSM.confirm, F.data.startswith("adm_pub:toggle_"))
async def adm_toggle_publish_option(callback: CallbackQuery, state: FSMContext, settings: Settings) -> None:
    data = await state.get_data()
    post_to_channel = bool(data.get("post_to_channel"))
    notify_vip = bool(data.get("notify_vip", True))
    if callback.data == "adm_pub:toggle_channel":
        post_to_channel = not post_to_channel
    elif callback.data == "adm_pub:toggle_vip":
        notify_vip = not notify_vip
    await state.update_data(post_to_channel=post_to_channel, notify_vip=notify_vip)
    if callback.message:
        await callback.message.edit_reply_markup(
            reply_markup=admin_publish_keyboard(post_to_channel, notify_vip, bool(settings.channel_id))
        )
    await callback.answer()


@router.callback_query(AddPropertyFSM.confirm, F.data == "adm_pub:confirm")
async def adm_publish_confirm(callback: CallbackQuery, state: FSMContext, db: Database, settings: Settings) -> None:
    data = await state.get_data()
    prop_id = await db.create_property(
        deal_type=data["deal_type"],
        property_type=data["property_type"],
        state_id=int(data["state_id"]),
        city_id=int(data["city_id"]),
        area_id=int(data["area_id"]),
        address=data.get("address"),
        title=data["title"],
        description=data["description"],
        area_sqm=float(data["area_sqm"]),
        rooms=data.get("rooms"),
        floor=data.get("floor"),
        price_usd=int(data["price_usd"]),
        price_uah=int(data["price_uah"]),
        contact_telegram=data.get("contact_telegram"),
        contact_phone=data.get("contact_phone"),
        has_generator=data.get("has_generator"),
        has_inverter=data.get("has_inverter"),
        pet_friendly=data.get("pet_friendly"),
        has_security=data.get("has_security"),
        has_pool=data.get("has_pool"),
        media=data.get("media") or [],
    )
    prop = await db.get_property(prop_id)
    channel_sent = False
    vip_count = 0
    if prop:
        channel_sent, vip_count = await broadcast_new_property(
            callback.bot,
            db,
            settings,
            prop,
            post_to_channel=bool(data.get("post_to_channel")),
            notify_vip=bool(data.get("notify_vip", True)),
        )

    await state.clear()
    summary = [
        f"🚀 <b>Об'єкт #{prop_id} успішно опубліковано!</b>",
        "Він вже доступний у пошуку бота та на вашій веб-сторінці.",
    ]
    if channel_sent:
        summary.append("📣 Надіслано у Telegram-канал.")
    if vip_count > 0:
        summary.append(f"🔔 VIP-сповіщення отримали: {vip_count} підписників.")

    if callback.message:
        await callback.message.answer("\n".join(summary), parse_mode="HTML")
    await _show_admin_menu(callback, edit=False)
    await callback.answer("Опубліковано!")


# ---------- Manage Existing Properties ----------


@router.callback_query(F.data == "adm:list")
async def cb_adm_list(callback: CallbackQuery, state: FSMContext, db: Database, settings: Settings) -> None:
    if not _is_admin(callback.from_user.id, settings):
        await callback.answer("Немає доступу", show_alert=True)
        return
    await state.clear()
    props = await db.list_properties(include_inactive=True, limit=30)
    if not props:
        if callback.message:
            await callback.message.edit_text(
                "У каталозі поки немає об'єктів.",
                reply_markup=admin_menu_keyboard(),
            )
        await callback.answer()
        return

    if callback.message:
        await callback.message.edit_text(
            f"📋 <b>Ваші об'єкти ({len(props)}):</b>\n🟢 — активний  |  ⚫ — продано / орендовано",
            parse_mode="HTML",
            reply_markup=admin_properties_list_keyboard(props),
        )
    await callback.answer()


@router.callback_query(F.data.startswith("adm_prop:"))
async def cb_adm_prop_detail(callback: CallbackQuery, db: Database, settings: Settings) -> None:
    if not _is_admin(callback.from_user.id, settings):
        await callback.answer("Немає доступу", show_alert=True)
        return
    prop_id = int(callback.data.split(":", 1)[1])
    prop = await db.get_property(prop_id)
    if not prop:
        await callback.answer("Об'єкт не знайдено", show_alert=True)
        return
    kb = admin_property_manage_keyboard(prop)
    if callback.message:
        await send_property_message(callback.bot, callback.message.chat.id, prop, settings, reply_markup=kb)
    await callback.answer()


@router.callback_query(F.data.startswith("adm_status:"))
async def cb_adm_toggle_status(callback: CallbackQuery, db: Database, settings: Settings) -> None:
    if not _is_admin(callback.from_user.id, settings):
        await callback.answer("Немає доступу", show_alert=True)
        return
    _, pid_str, new_status = callback.data.split(":", 2)
    prop_id = int(pid_str)
    await db.update_property_status(prop_id, new_status)
    prop = await db.get_property(prop_id)
    if prop and callback.message:
        await callback.message.answer("🏷 Статус об'єкта оновлено!", reply_markup=admin_property_manage_keyboard(prop))
    await callback.answer("Статус оновлено")


@router.callback_query(F.data.startswith("adm_edit_price:"))
async def cb_adm_edit_price(callback: CallbackQuery, state: FSMContext, settings: Settings) -> None:
    if not _is_admin(callback.from_user.id, settings):
        await callback.answer("Немає доступу", show_alert=True)
        return
    prop_id = int(callback.data.split(":", 1)[1])
    await state.set_state(EditPriceFSM.price_usd)
    await state.update_data(edit_prop_id=prop_id)
    if callback.message:
        await callback.message.answer(
            "💵 Введіть нову ціну в <b>USD ($)</b>:",
            parse_mode="HTML",
            reply_markup=admin_cancel_keyboard(),
        )
    await callback.answer()


@router.message(EditPriceFSM.price_usd)
async def msg_edit_price_usd(message: Message, state: FSMContext, db: Database, settings: Settings) -> None:
    usd = _parse_positive_int(message.text or "")
    if usd is None:
        await message.answer("Введіть коректну суму в USD (ціле число).")
        return
    rate, source = await fetch_live_usd_uah_rate(db, settings)
    suggested_uah = int(round(usd * rate / 100.0) * 100)
    await state.update_data(new_usd=usd)
    await state.set_state(EditPriceFSM.price_uah)
    await message.answer(
        f"Нова ціна в USD: <b>{format_usd(usd)}</b>\n"
        f"Введіть нову ціну в <b>UAH (₴)</b> або натисніть «Авто» (курс <b>{rate:.2f} ₴</b> • {source}):",
        parse_mode="HTML",
        reply_markup=admin_uah_auto_keyboard(suggested_uah),
    )


@router.callback_query(EditPriceFSM.price_uah, F.data.startswith("adm_uah_auto:"))
async def cb_edit_price_uah_auto(callback: CallbackQuery, state: FSMContext, db: Database) -> None:
    uah = int(callback.data.split(":", 1)[1])
    data = await state.get_data()
    prop_id = int(data["edit_prop_id"])
    usd = int(data["new_usd"])
    await db.update_property_price(prop_id, usd, uah)
    await state.clear()
    if callback.message:
        await callback.message.answer(f"✅ Ціну оновлено: <b>{format_usd(usd)}</b> | {format_uah(uah)}", parse_mode="HTML")
    await _show_admin_menu(callback, edit=False)
    await callback.answer()


@router.message(EditPriceFSM.price_uah)
async def msg_edit_price_uah(message: Message, state: FSMContext, db: Database) -> None:
    uah = _parse_positive_int(message.text or "")
    if uah is None:
        await message.answer("Введіть коректну суму в UAH або скористайтеся кнопкою «Авто».")
        return
    data = await state.get_data()
    prop_id = int(data["edit_prop_id"])
    usd = int(data["new_usd"])
    await db.update_property_price(prop_id, usd, uah)
    await state.clear()
    await message.answer(f"✅ Ціну оновлено: <b>{format_usd(usd)}</b> | {format_uah(uah)}", parse_mode="HTML")
    await _show_admin_menu(message)


@router.callback_query(F.data.startswith("adm_del_ask:"))
async def cb_adm_del_ask(callback: CallbackQuery, settings: Settings) -> None:
    if not _is_admin(callback.from_user.id, settings):
        await callback.answer("Немає доступу", show_alert=True)
        return
    prop_id = int(callback.data.split(":", 1)[1])
    if callback.message:
        await callback.message.answer(
            "Ви впевнені, що хочете видалити цей об'єкт назавжди?",
            reply_markup=admin_delete_confirm_keyboard(prop_id),
        )
    await callback.answer()


@router.callback_query(F.data.startswith("adm_del_yes:"))
async def cb_adm_del_yes(callback: CallbackQuery, db: Database, settings: Settings) -> None:
    if not _is_admin(callback.from_user.id, settings):
        await callback.answer("Немає доступу", show_alert=True)
        return
    prop_id = int(callback.data.split(":", 1)[1])
    media_paths = await db.delete_property(prop_id)
    for rel in media_paths:
        if rel.startswith("seed_"):
            continue
        p = settings.uploads_dir / rel
        if p.exists():
            p.unlink(missing_ok=True)
    if callback.message:
        await callback.message.answer("🗑 Об'єкт видалено.")
    await _show_admin_menu(callback, edit=False)
    await callback.answer("Видалено")


# ---------- Bio Editor ----------


@router.callback_query(F.data == "adm:bio")
async def cb_adm_bio(callback: CallbackQuery, state: FSMContext, db: Database, settings: Settings) -> None:
    if not _is_admin(callback.from_user.id, settings):
        await callback.answer("Немає доступу", show_alert=True)
        return
    await state.clear()
    profile = await db.get_profile()
    preview = format_bio_text(profile)
    if callback.message:
        await callback.message.edit_text(
            f"👤 <b>Редактор Біо</b>\n\nПоточний вигляд:\n\n{preview}\n\nОберіть, що бажаєте змінити:",
            parse_mode="HTML",
            reply_markup=admin_bio_keyboard(),
        )
    await callback.answer()


@router.callback_query(F.data.startswith("adm_bio_edit:"))
async def cb_adm_bio_field(callback: CallbackQuery, state: FSMContext, settings: Settings) -> None:
    if not _is_admin(callback.from_user.id, settings):
        await callback.answer("Немає доступу", show_alert=True)
        return
    field = callback.data.split(":", 1)[1]
    if field not in BIO_FIELD_PROMPTS:
        await callback.answer("Невідоме поле")
        return
    await state.set_state(EditBioFSM.field_value)
    await state.update_data(bio_field=field)
    if callback.message:
        await callback.message.edit_text(
            BIO_FIELD_PROMPTS[field],
            parse_mode="HTML",
            reply_markup=admin_cancel_keyboard("adm:bio"),
        )
    await callback.answer()


@router.message(EditBioFSM.field_value)
async def msg_adm_bio_saved(message: Message, state: FSMContext, db: Database) -> None:
    val = (message.text or "").strip()
    if not val:
        await message.answer("Текст не може бути порожнім.")
        return
    data = await state.get_data()
    field = data["bio_field"]
    await db.set_profile_field(field, val)
    await state.clear()
    await message.answer("✅ Біографію оновлено! Зміни одразу з'явилися в боті та на сторінці.")
    profile = await db.get_profile()
    await message.answer(
        f"Поточний вигляд:\n\n{format_bio_text(profile)}",
        parse_mode="HTML",
        reply_markup=admin_bio_keyboard(),
    )


@router.callback_query(F.data == "adm_bio_photo")
async def cb_adm_bio_photo(callback: CallbackQuery, state: FSMContext, settings: Settings) -> None:
    if not _is_admin(callback.from_user.id, settings):
        await callback.answer("Немає доступу", show_alert=True)
        return
    await state.set_state(EditBioFSM.portrait_photo)
    if callback.message:
        await callback.message.edit_text(
            "🖼 Надішліть ваше портретне фото — воно відображатиметься у розділі «Про Ангеліну» та на сторінці портфоліо:",
            reply_markup=admin_cancel_keyboard("adm:bio"),
        )
    await callback.answer()


@router.message(EditBioFSM.portrait_photo, F.photo)
async def msg_adm_bio_photo_saved(message: Message, state: FSMContext, db: Database, settings: Settings) -> None:
    photo = message.photo[-1]
    filename = await _download_telegram_photo(message.bot, photo.file_id, settings.uploads_dir, prefix="portrait")
    await db.set_profile_field("portrait_path", filename)
    await db.set_profile_field("portrait_file_id", photo.file_id)
    await state.clear()
    await message.answer("✅ Фото профілю оновлено!", reply_markup=admin_bio_keyboard())


@router.message(EditBioFSM.portrait_photo)
async def msg_adm_bio_photo_invalid(message: Message) -> None:
    await message.answer(
        "Будь ласка, надішліть саме фотографію або натисніть «Скасувати».",
        reply_markup=admin_cancel_keyboard("adm:bio"),
    )


# ---------- Currency Rate & Stats ----------


@router.callback_query(F.data == "adm:rate")
async def cb_adm_rate(callback: CallbackQuery, state: FSMContext, db: Database, settings: Settings) -> None:
    if not _is_admin(callback.from_user.id, settings):
        await callback.answer("Немає доступу", show_alert=True)
        return
    current = await db.get_usd_uah_rate(settings.default_usd_uah_rate)
    await state.set_state(EditRateFSM.rate_value)
    if callback.message:
        await callback.message.edit_text(
            f"💱 Поточний курс авторозрахунку: <b>1 USD = {current:.2f} UAH</b>\n\n"
            "Введіть новий курс (наприклад: <code>41.8</code>):",
            parse_mode="HTML",
            reply_markup=admin_cancel_keyboard(),
        )
    await callback.answer()


@router.message(EditRateFSM.rate_value)
async def msg_adm_rate_saved(message: Message, state: FSMContext, db: Database) -> None:
    val = _parse_positive_float(message.text or "")
    if val is None:
        await message.answer("Введіть коректне число, наприклад <code>41.8</code>.", parse_mode="HTML")
        return
    await db.set_profile_field("usd_uah_rate", f"{val:.2f}")
    await state.clear()
    await message.answer(f"✅ Курс оновлено: <b>1 USD = {val:.2f} UAH</b>", parse_mode="HTML")
    await _show_admin_menu(message)


@router.callback_query(F.data == "adm:stats")
async def cb_adm_stats(callback: CallbackQuery, db: Database, settings: Settings) -> None:
    if not _is_admin(callback.from_user.id, settings):
        await callback.answer("Немає доступу", show_alert=True)
        return
    active = await db.list_properties(include_inactive=False, limit=500)
    all_props = await db.list_properties(include_inactive=True, limit=500)
    subs = await db.count_active_subscribers()
    total_views = await db.get_total_views()
    channel_members = await refresh_channel_member_count(callback.bot, db, settings)
    rate = await db.get_usd_uah_rate(settings.default_usd_uah_rate)

    text = (
        "📊 <b>Статистика портфоліо</b>\n\n"
        f"🟢 Активних об'єктів: <b>{len(active)}</b>\n"
        f"📁 Усього в базі: <b>{len(all_props)}</b>\n"
        f"👁 Переглядів об'єктів: <b>{total_views}</b>\n"
        f"📣 Підписників Telegram-каналу: <b>{channel_members}</b>\n"
        f"🔔 VIP-підписників сповіщень бота: <b>{subs}</b>\n"
        f"💱 Курс USD/UAH: <b>{rate:.2f} ₴</b>\n"
        f"🌐 Веб-сторінка: <code>{escape_html(settings.public_url)}</code>"
    )
    if callback.message:
        await callback.message.edit_text(text, parse_mode="HTML", reply_markup=admin_menu_keyboard())
    await callback.answer()
