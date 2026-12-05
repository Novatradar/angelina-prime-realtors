from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from app.bot.helpers import (
    notify_admins_of_inquiry,
    refresh_channel_member_count,
    send_property_gallery,
    send_property_message,
)
from app.bot.keyboards import (
    bio_keyboard,
    deal_type_keyboard,
    location_list_keyboard,
    main_menu_keyboard,
    property_card_keyboard,
    property_type_keyboard,
)
from app.config import Settings
from app.database import Database
from app.texts import DEAL_LABELS, PROPERTY_TYPE_PLURAL, build_share_url, escape_html, format_bio_text

router = Router()
_bot_username_cache: dict[str, str] = {}


async def _get_bot_username(bot: Any) -> str:
    cached = _bot_username_cache.get("username")
    if cached:
        return cached
    try:
        me = await bot.get_me()
        if me.username:
            _bot_username_cache["username"] = me.username
            return me.username
    except Exception:
        pass
    return ""


class InquiryFSM(StatesGroup):
    waiting_contact = State()


def _welcome_text(profile: dict[str, str]) -> str:
    brand = escape_html(profile.get("brand_name", "Angelina • PrimeRealtors"))
    return (
        f"<b>{brand}</b>\n"
        "<i>Приватна колекція елітної нерухомості</i>\n\n"
        "Вітаю. Тут зібрані апартаменти, резиденції, офіси, паркомісця та комори "
        "для купівлі й оренди в найкращих локаціях.\n\n"
        "Оберіть потрібний розділ:"
    )


async def _show_main_menu(
    target: Message | CallbackQuery,
    db: Database,
    settings: Settings,
    *,
    edit: bool = False,
) -> None:
    user = target.from_user
    user_id = user.id if user else 0
    is_sub = await db.is_subscriber(user_id)
    is_admin = user_id in settings.admin_ids
    profile = await db.get_profile()
    kb = main_menu_keyboard(is_sub, is_admin, settings.public_url, settings.channel_id)
    text = _welcome_text(profile)

    if isinstance(target, CallbackQuery):
        if edit and target.message:
            try:
                await target.message.edit_text(text, parse_mode="HTML", reply_markup=kb)
                return
            except Exception:
                pass
        if target.message:
            await target.message.answer(text, parse_mode="HTML", reply_markup=kb)
    else:
        await target.answer(text, parse_mode="HTML", reply_markup=kb)


@router.message(CommandStart())
async def cmd_start(message: Message, command: CommandObject, state: FSMContext, db: Database, settings: Settings) -> None:
    await state.clear()
    args = (command.args or "").strip()
    if args.startswith("prop_") and args[5:].isdigit():
        prop_id = int(args[5:])
        prop = await db.get_property(prop_id)
        if prop:
            prop["views_count"] = await db.increment_property_views(prop_id)
            profile = await db.get_profile()
            await state.update_data(search_results=[prop_id])
            bot_username = await _get_bot_username(message.bot)
            kb = _build_result_keyboard(prop, 0, 1, settings, bot_username=bot_username)
            await send_property_message(message.bot, message.chat.id, prop, settings, reply_markup=kb, profile=profile)
            return
    await _show_main_menu(message, db, settings)


@router.message(Command("myid"))
async def cmd_myid(message: Message) -> None:
    uid = message.from_user.id if message.from_user else 0
    await message.answer(
        f"🆔 Ваш Telegram ID: <code>{uid}</code>\n\n"
        "Цей номер використовується для налаштування доступу до кабінету адміністратора.",
        parse_mode="HTML",
    )


@router.callback_query(F.data == "menu:home")
async def cb_home(callback: CallbackQuery, state: FSMContext, db: Database, settings: Settings) -> None:
    await state.clear()
    await _show_main_menu(callback, db, settings, edit=True)
    await callback.answer()


@router.callback_query(F.data == "sub:toggle")
async def cb_toggle_sub(callback: CallbackQuery, db: Database, settings: Settings) -> None:
    user = callback.from_user
    currently = await db.is_subscriber(user.id)
    new_state = not currently
    await db.set_subscriber(
        user_id=user.id,
        username=user.username,
        full_name=user.full_name,
        is_active=new_state,
    )
    toast = "Сповіщення увімкнено" if new_state else "Сповіщення вимкнено"
    await callback.answer(toast)
    if callback.message:
        info = (
            "<b>Сповіщення увімкнено.</b>\n"
            "Щойно Ангеліна додасть новий об'єкт, ви отримаєте повідомлення з фото та деталями прямо тут у боті. "
            "Вимкнути можна будь-коли."
            if new_state
            else "<b>Сповіщення вимкнено.</b>\nВи більше не отримуватимете автоматичні повідомлення про нові об'єкти."
        )
        await callback.message.answer(info, parse_mode="HTML")
    await _show_main_menu(callback, db, settings, edit=False)


@router.callback_query(F.data == "bio:view")
async def cb_bio_view(callback: CallbackQuery, db: Database, settings: Settings) -> None:
    profile = await db.get_profile()
    text = format_bio_text(profile)
    kb = bio_keyboard(profile.get("telegram_handle"), settings.public_url)

    portrait_file_id = profile.get("portrait_file_id")
    portrait_path = profile.get("portrait_path")
    has_photo = False
    if callback.message:
        if portrait_file_id:
            await callback.message.answer_photo(portrait_file_id, caption=text, parse_mode="HTML", reply_markup=kb)
            has_photo = True
        elif portrait_path and (settings.uploads_dir / portrait_path).exists():
            from aiogram.types import FSInputFile

            await callback.message.answer_photo(
                FSInputFile(settings.uploads_dir / portrait_path),
                caption=text,
                parse_mode="HTML",
                reply_markup=kb,
            )
            has_photo = True
        if not has_photo:
            try:
                await callback.message.edit_text(text, parse_mode="HTML", reply_markup=kb)
            except Exception:
                await callback.message.answer(text, parse_mode="HTML", reply_markup=kb)
    await callback.answer()


# ---------- Search Flow: Deal -> Property Type -> State -> City -> Area ----------


@router.callback_query(F.data == "search:start")
async def cb_search_start(callback: CallbackQuery, state: FSMContext) -> None:
    await state.update_data(deal_type=None, property_type=None, state_id=None, city_id=None, area_id=None)
    text = "💎 <b>Підбір нерухомості</b>\n\nКрок 1 з 5 — Оберіть формат угоди:"
    if callback.message:
        try:
            await callback.message.edit_text(text, parse_mode="HTML", reply_markup=deal_type_keyboard("search_deal"))
        except Exception:
            await callback.message.answer(text, parse_mode="HTML", reply_markup=deal_type_keyboard("search_deal"))
    await callback.answer()


@router.callback_query(F.data.startswith("quick:"))
async def cb_quick_deal(callback: CallbackQuery, state: FSMContext) -> None:
    deal = callback.data.split(":", 1)[1]
    await state.update_data(deal_type=deal, property_type=None, state_id=None, city_id=None, area_id=None)
    deal_name = DEAL_LABELS.get(deal, deal)
    text = f"💎 <b>{deal_name}</b>\n\nКрок 2 з 5 — Оберіть категорію об'єкта:"
    if callback.message:
        await callback.message.edit_text(
            text,
            parse_mode="HTML",
            reply_markup=property_type_keyboard("search_ptype", include_all=True, back_cb="search:start"),
        )
    await callback.answer()


@router.callback_query(F.data.startswith("search_deal:"))
async def cb_search_deal(callback: CallbackQuery, state: FSMContext) -> None:
    raw = callback.data.split(":", 1)[1]
    deal = None if raw == "all" else raw
    await state.update_data(deal_type=deal)
    label = DEAL_LABELS.get(deal, "Усі угоди") if deal else "Усі угоди"
    text = f"💎 <b>{label}</b>\n\nКрок 2 з 5 — Оберіть категорію нерухомості:"
    if callback.message:
        await callback.message.edit_text(
            text,
            parse_mode="HTML",
            reply_markup=property_type_keyboard("search_ptype", include_all=True, back_cb="search:start"),
        )
    await callback.answer()


@router.callback_query(F.data.startswith("search_ptype:"))
async def cb_search_ptype(callback: CallbackQuery, state: FSMContext, db: Database) -> None:
    raw = callback.data.split(":", 1)[1]
    ptype = None if raw == "all" else raw
    await state.update_data(property_type=ptype)
    states = await db.list_states(only_with_active=True)
    if not states:
        states = await db.list_states(only_with_active=False)

    label = PROPERTY_TYPE_PLURAL.get(ptype, "Усі категорії") if ptype else "Усі категорії"
    text = f"📍 <b>{label}</b>\n\nКрок 3 з 5 — Оберіть область:"
    kb = location_list_keyboard(
        states,
        prefix="search_state",
        back_cb="search:back_ptype",
        include_all=True,
        all_label="✨ Вся Україна (усі області)",
    )
    if callback.message:
        await callback.message.edit_text(text, parse_mode="HTML", reply_markup=kb)
    await callback.answer()


@router.callback_query(F.data == "search:back_ptype")
async def cb_back_ptype(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    deal = data.get("deal_type")
    label = DEAL_LABELS.get(deal, "Усі угоди") if deal else "Усі угоди"
    text = f"💎 <b>{label}</b>\n\nКрок 2 з 5 — Оберіть категорію нерухомості:"
    if callback.message:
        await callback.message.edit_text(
            text,
            parse_mode="HTML",
            reply_markup=property_type_keyboard("search_ptype", include_all=True, back_cb="search:start"),
        )
    await callback.answer()


@router.callback_query(F.data.startswith("search_state:"))
async def cb_search_state(callback: CallbackQuery, state: FSMContext, db: Database, settings: Settings) -> None:
    raw = callback.data.split(":", 1)[1]
    if raw == "all":
        await state.update_data(state_id=None, city_id=None, area_id=None)
        await _execute_search(callback, state, db, settings)
        return

    state_id = int(raw)
    await state.update_data(state_id=state_id, city_id=None, area_id=None)
    cities = await db.list_cities(state_id, only_with_active=True)
    if not cities:
        cities = await db.list_cities(state_id, only_with_active=False)

    if not cities:
        await _execute_search(callback, state, db, settings)
        return

    text = "📍 Крок 4 з 5 — Оберіть місто:"
    kb = location_list_keyboard(
        cities,
        prefix="search_city",
        back_cb="search:back_state",
        include_all=True,
        all_label="✨ Усі міста області",
    )
    if callback.message:
        await callback.message.edit_text(text, parse_mode="HTML", reply_markup=kb)
    await callback.answer()


@router.callback_query(F.data == "search:back_state")
async def cb_back_state(callback: CallbackQuery, state: FSMContext, db: Database) -> None:
    data = await state.get_data()
    ptype = data.get("property_type")
    states = await db.list_states(only_with_active=True)
    if not states:
        states = await db.list_states(only_with_active=False)
    label = PROPERTY_TYPE_PLURAL.get(ptype, "Усі категорії") if ptype else "Усі категорії"
    text = f"📍 <b>{label}</b>\n\nКрок 3 з 5 — Оберіть область:"
    kb = location_list_keyboard(
        states,
        prefix="search_state",
        back_cb="search:back_ptype",
        include_all=True,
        all_label="✨ Вся Україна (усі області)",
    )
    if callback.message:
        await callback.message.edit_text(text, parse_mode="HTML", reply_markup=kb)
    await callback.answer()


@router.callback_query(F.data.startswith("search_city:"))
async def cb_search_city(callback: CallbackQuery, state: FSMContext, db: Database, settings: Settings) -> None:
    raw = callback.data.split(":", 1)[1]
    if raw == "all":
        await state.update_data(city_id=None, area_id=None)
        await _execute_search(callback, state, db, settings)
        return

    city_id = int(raw)
    await state.update_data(city_id=city_id, area_id=None)
    areas = await db.list_areas(city_id, only_with_active=True)
    if not areas:
        areas = await db.list_areas(city_id, only_with_active=False)

    if not areas:
        await _execute_search(callback, state, db, settings)
        return

    text = "📍 Крок 5 з 5 — Оберіть район:"
    kb = location_list_keyboard(
        areas,
        prefix="search_area",
        back_cb="search:back_city",
        include_all=True,
        all_label="✨ Усі райони міста",
    )
    if callback.message:
        await callback.message.edit_text(text, parse_mode="HTML", reply_markup=kb)
    await callback.answer()


@router.callback_query(F.data == "search:back_city")
async def cb_back_city(callback: CallbackQuery, state: FSMContext, db: Database) -> None:
    data = await state.get_data()
    state_id = data.get("state_id")
    if not state_id:
        await cb_back_state(callback, state, db)
        return
    cities = await db.list_cities(int(state_id), only_with_active=True)
    if not cities:
        cities = await db.list_cities(int(state_id), only_with_active=False)
    kb = location_list_keyboard(
        cities,
        prefix="search_city",
        back_cb="search:back_state",
        include_all=True,
        all_label="✨ Усі міста області",
    )
    if callback.message:
        await callback.message.edit_text("📍 Крок 4 з 5 — Оберіть місто:", parse_mode="HTML", reply_markup=kb)
    await callback.answer()


@router.callback_query(F.data.startswith("search_area:"))
async def cb_search_area(callback: CallbackQuery, state: FSMContext, db: Database, settings: Settings) -> None:
    raw = callback.data.split(":", 1)[1]
    area_id = None if raw == "all" else int(raw)
    await state.update_data(area_id=area_id)
    await _execute_search(callback, state, db, settings)


def _build_result_keyboard(
    prop: dict,
    index: int,
    total: int,
    settings: Settings,
    *,
    bot_username: str = "",
):
    share_url = build_share_url(prop, bot_username=bot_username, public_url=settings.public_url)
    kb = property_card_keyboard(
        prop["id"],
        index,
        total,
        public_url=settings.public_url,
        share_url=share_url,
    )
    media = prop.get("media") or []
    if len(media) > 1:
        builder = InlineKeyboardBuilder.from_markup(kb)
        # Insert gallery button right after navigation / inquiry
        rows = list(builder.export())
        gallery_row = [InlineKeyboardButton(text=f"Усі фото ({len(media)})", callback_data=f"gallery:{prop['id']}")]
        rows.insert(1 if total > 1 else 0, gallery_row)
        return InlineKeyboardBuilder(markup=rows).as_markup()
    return kb


async def _execute_search(callback: CallbackQuery, state: FSMContext, db: Database, settings: Settings) -> None:
    data = await state.get_data()
    props = await db.list_properties(
        deal_type=data.get("deal_type"),
        property_type=data.get("property_type"),
        state_id=data.get("state_id"),
        city_id=data.get("city_id"),
        area_id=data.get("area_id"),
        include_inactive=False,
    )
    if not props:
        builder = InlineKeyboardBuilder()
        builder.row(InlineKeyboardButton(text="Змінити параметри пошуку", callback_data="search:start"))
        builder.row(InlineKeyboardButton(text="Увімкнути сповіщення про нові об'єкти", callback_data="sub:toggle"))
        builder.row(InlineKeyboardButton(text="Головне меню", callback_data="menu:home"))
        if callback.message:
            await callback.message.edit_text(
                "На жаль, за обраними параметрами наразі немає активних об'єктів.\n\n"
                "Спробуйте розширити фільтр або увімкніть VIP-сповіщення, щоб отримати нові пропозиції першими.",
                reply_markup=builder.as_markup(),
            )
        await callback.answer()
        return

    await state.update_data(search_results=[p["id"] for p in props])
    prop = props[0]
    prop["views_count"] = await db.increment_property_views(prop["id"])
    profile = await db.get_profile()
    bot_username = await _get_bot_username(callback.bot)
    kb = _build_result_keyboard(prop, 0, len(props), settings, bot_username=bot_username)
    if callback.message:
        await send_property_message(callback.bot, callback.message.chat.id, prop, settings, reply_markup=kb, profile=profile)
    await callback.answer(f"Знайдено об'єктів: {len(props)}")


@router.callback_query(F.data == "res:noop")
async def cb_res_noop(callback: CallbackQuery) -> None:
    await callback.answer()


@router.callback_query(F.data.startswith("res:page:"))
async def cb_res_page(callback: CallbackQuery, state: FSMContext, db: Database, settings: Settings) -> None:
    idx = int(callback.data.split(":")[-1])
    data = await state.get_data()
    ids: list[int] = data.get("search_results") or []
    if not ids:
        await callback.answer("Сесію пошуку оновлено. Почніть новий пошук.", show_alert=True)
        return
    idx = idx % len(ids)
    prop = await db.get_property(ids[idx])
    if not prop:
        await callback.answer("Об'єкт не знайдено.", show_alert=True)
        return
    prop["views_count"] = await db.increment_property_views(prop["id"])
    profile = await db.get_profile()
    bot_username = await _get_bot_username(callback.bot)
    kb = _build_result_keyboard(prop, idx, len(ids), settings, bot_username=bot_username)
    if callback.message:
        await send_property_message(callback.bot, callback.message.chat.id, prop, settings, reply_markup=kb, profile=profile)
    await callback.answer()


@router.callback_query(F.data.startswith("gallery:"))
async def cb_gallery(callback: CallbackQuery, db: Database, settings: Settings) -> None:
    prop_id = int(callback.data.split(":", 1)[1])
    prop = await db.get_property(prop_id)
    if not prop or not callback.message:
        await callback.answer("Фото не знайдено.")
        return
    sent = await send_property_gallery(callback.bot, callback.message.chat.id, prop, settings)
    await callback.answer("Фото надіслано" if sent else "Додаткових фото немає")


@router.message(Command("support"))
async def cmd_support(message: Message, state: FSMContext, db: Database, settings: Settings) -> None:
    await state.clear()
    await _send_support_screen(message, db, settings, prop_id=None)


@router.callback_query(F.data.startswith("support:"))
async def cb_support(callback: CallbackQuery, state: FSMContext, db: Database, settings: Settings) -> None:
    raw = callback.data.split(":", 1)[1]
    prop_id = int(raw) if raw.isdigit() else None
    await state.set_state(InquiryFSM.waiting_contact)
    await state.update_data(inquiry_prop_id=prop_id)
    await _send_support_screen(callback, db, settings, prop_id=prop_id)
    await callback.answer()


async def _send_support_screen(
    target: Message | CallbackQuery,
    db: Database,
    settings: Settings,
    *,
    prop_id: int | None,
) -> None:
    bot = target.bot
    channel_count = await refresh_channel_member_count(bot, db, settings)
    profile = await db.get_profile()
    prop = await db.get_property(prop_id) if prop_id else None

    lines = ["<b>Підтримка клієнтів • PrimeRealtors</b>", ""]
    if prop:
        lines.append(f"<b>Обраний об'єкт:</b> <code>#{prop['id']}</code> — {escape_html(prop['title'])}")
        lines.append(f"<b>Переглядів об'єкта:</b> {int(prop.get('views_count') or 0)}")
        lines.append("")
    tg_handle = (prop.get("contact_telegram") if prop else None) or profile.get("telegram_handle")
    phone_val = (prop.get("contact_phone") if prop else None) or profile.get("phone")
    if profile.get("office_address"):
        lines.append(f"<b>Контактна адреса:</b> {escape_html(profile['office_address'])}")
    if tg_handle:
        lines.append(f"<b>Telegram:</b> {escape_html(tg_handle)}")
    if phone_val:
        lines.append(f"<b>Телефон:</b> {escape_html(phone_val)}")
    if profile.get("support_contact"):
        lines.append(f"<b>Підтримка:</b> {escape_html(profile['support_contact'])}")
    if channel_count:
        lines.append(f"<b>Підписників каналу:</b> {channel_count}")
    lines.extend(["", "Напишіть ваше запитання або номер телефону нижче — повідомлення миттєво надійде Ангеліні."])

    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="Написати через мій Telegram", callback_data="inq:quick"))
    builder.row(InlineKeyboardButton(text="Головне меню", callback_data="menu:home"))
    text = "\n".join(lines)

    if isinstance(target, CallbackQuery) and target.message:
        await target.message.answer(text, parse_mode="HTML", reply_markup=builder.as_markup())
    elif isinstance(target, Message):
        await target.answer(text, parse_mode="HTML", reply_markup=builder.as_markup())


# ---------- Inquiries & Direct Contact ----------


@router.callback_query(F.data.startswith("inquire:"))
async def cb_inquire_prop(callback: CallbackQuery, state: FSMContext, db: Database) -> None:
    prop_id = int(callback.data.split(":", 1)[1])
    prop = await db.get_property(prop_id)
    await state.set_state(InquiryFSM.waiting_contact)
    await state.update_data(inquiry_prop_id=prop_id)

    title = escape_html(prop["title"]) if prop else f"#{prop_id}"
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="Надіслати без номера (через мій Telegram)", callback_data="inq:quick"))
    builder.row(InlineKeyboardButton(text="Скасувати", callback_data="menu:home"))

    if callback.message:
        await callback.message.answer(
            f"✨ <b>Приватний перегляд: {title}</b>\n\n"
            "Введіть ваш номер телефону або зручний час для зв'язку — Ангеліна отримає запит миттєво:",
            parse_mode="HTML",
            reply_markup=builder.as_markup(),
        )
    await callback.answer()


@router.callback_query(F.data == "contact:direct")
async def cb_contact_direct(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(InquiryFSM.waiting_contact)
    await state.update_data(inquiry_prop_id=None)

    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="Зв'язатися через мій Telegram", callback_data="inq:quick"))
    builder.row(InlineKeyboardButton(text="Скасувати", callback_data="menu:home"))

    if callback.message:
        await callback.message.answer(
            "✉️ <b>Персональний запит до Ангеліни</b>\n\n"
            "Напишіть ваш телефон або короткий коментар (наприклад, який район або бюджет вас цікавить):",
            parse_mode="HTML",
            reply_markup=builder.as_markup(),
        )
    await callback.answer()


@router.callback_query(InquiryFSM.waiting_contact, F.data == "inq:quick")
async def cb_inquiry_quick(callback: CallbackQuery, state: FSMContext, db: Database, settings: Settings) -> None:
    data = await state.get_data()
    prop_id = data.get("inquiry_prop_id")
    user = callback.from_user
    prop = await db.get_property(prop_id) if prop_id else None
    contact_str = f"@{user.username}" if user.username else f"Telegram ID: {user.id}"

    await db.create_inquiry(
        property_id=prop_id,
        user_id=user.id,
        username=user.username,
        full_name=user.full_name,
        contact_info=contact_str,
        note="Швидкий запит з бота",
    )
    await notify_admins_of_inquiry(
        callback.bot,
        settings,
        full_name=user.full_name,
        username=user.username,
        contact_info=contact_str,
        note=None,
        prop=prop,
        source_label="Telegram-бот",
    )
    await state.clear()
    if callback.message:
        await callback.message.answer(
            "🖤 Дякуємо! Ваш запит передано Ангеліні. Вона зв'яжеться з вами найближчим часом.",
        )
    await _show_main_menu(callback, db, settings, edit=False)
    await callback.answer()


@router.message(InquiryFSM.waiting_contact)
async def msg_inquiry_text(message: Message, state: FSMContext, db: Database, settings: Settings) -> None:
    data = await state.get_data()
    prop_id = data.get("inquiry_prop_id")
    user = message.from_user
    text = (message.text or "").strip()
    if not text:
        await message.answer("Будь ласка, напишіть ваш контакт або коментар текстом.")
        return

    prop = await db.get_property(prop_id) if prop_id else None
    contact_str = text
    await db.create_inquiry(
        property_id=prop_id,
        user_id=user.id if user else None,
        username=user.username if user else None,
        full_name=user.full_name if user else "Клієнт",
        contact_info=contact_str,
        note=None,
    )
    await notify_admins_of_inquiry(
        message.bot,
        settings,
        full_name=user.full_name if user else "Клієнт",
        username=user.username if user else None,
        contact_info=contact_str,
        note=None,
        prop=prop,
        source_label="Telegram-бот",
    )
    await state.clear()
    await message.answer("🖤 Дякуємо! Ваш запит успішно надіслано Ангеліні.")
    await _show_main_menu(message, db, settings)
