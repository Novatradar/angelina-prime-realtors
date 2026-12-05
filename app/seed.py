from __future__ import annotations

import shutil
from pathlib import Path

from app.config import Settings
from app.database import Database

SEED_ASSETS_DIR = Path(__file__).resolve().parent / "seed_assets"

DEFAULT_LOCATIONS: dict[str, dict[str, list[str]]] = {
    "Київська область": {
        "Київ": ["Печерський", "Липки", "Поділ", "Голосіївський", "Оболонський", "Шевченківський"],
        "Козин (Конча-Заспа)": ["Велика Дамба", "Сосновий бір", "Річковий квартал"],
        "Ірпінь / Буча": ["Лісова Буча", "Центральний парк"],
    },
    "Львівська область": {
        "Львів": ["Центр (Старе місто)", "Личаківський", "Франківський", "Стрийський парк"],
    },
    "Одеська область": {
        "Одеса": ["Аркадія", "Французький бульвар", "Приморський", "Великий Фонтан"],
    },
    "Івано-Франківська область": {
        "Буковель / Поляниця": ["Центральна зона", "Панорамні шале"],
    },
}

DEFAULT_PROFILE = {
    "brand_name": "Angelina • PrimeRealtors",
    "tagline": "Елітна нерухомість • Приватна колекція",
    "bio_text": (
        "Персональний брокер з елітної нерухомості преміум-класу. "
        "Працюю з приватними резиденціями, видовими пентхаусами, "
        "закритими пропозиціями та інвестиційними активами. "
        "Бездоганна конфіденційність, індивідуальний підбір та повний супровід угоди."
    ),
    "experience_years": "Преміальний сегмент та закриті продажі",
    "deals_highlight": "Пентхауси, резиденції, апартаменти класу De Luxe",
    "telegram_handle": "@PrimeRealtors",
    "phone": "+380 67 000 00 00",
    "instagram": "@angelina.primerealtors",
    "office_address": "Київ, вул. Інститутська, 18А (Prime Lounge)",
    "support_contact": "@PrimeRealtors • Щодня 09:00–21:00",
    "channel_members_count": "0",
    "usd_uah_rate": "41.50",
}


async def seed_initial_data(
    db: Database,
    settings: Settings,
    *,
    include_sample_properties: bool = False,
) -> None:
    defaults = dict(DEFAULT_PROFILE)
    defaults["usd_uah_rate"] = f"{settings.default_usd_uah_rate:.2f}"
    await db.set_profile_defaults(defaults)

    # Seed location hierarchy idempotently
    loc_ids: dict[tuple[str, str, str], tuple[int, int, int]] = {}
    for state_name, cities in DEFAULT_LOCATIONS.items():
        state_id = await db.get_or_create_state(state_name)
        for city_name, areas in cities.items():
            city_id = await db.get_or_create_city(state_id, city_name)
            for area_name in areas:
                area_id = await db.get_or_create_area(city_id, area_name)
                loc_ids[(state_name, city_name, area_name)] = (state_id, city_id, area_id)

    if not include_sample_properties or await db.count_properties() > 0:
        return

    samples = [
        {
            "loc": ("Київська область", "Київ", "Липки"),
            "address": "вул. Шовковична / Інститутська",
            "deal_type": "sale",
            "property_type": "apartment",
            "title": "Панорамний пентхаус з терасою на Липках",
            "description": (
                "Ексклюзивний дворівневий пентхаус в урядовому кварталі з панорамою на історичний центр та Дніпро. "
                "Оздоблення з натурального травертину, висота стель 4.2 м, система «розумний дім», "
                "приватний ліфт та власна видова тераса 65 м²."
            ),
            "area_sqm": 248.0,
            "rooms": "4",
            "floor": "18-19 / 19",
            "price_usd": 1250000,
            "price_uah": 51875000,
            "has_inverter": True,
            "pet_friendly": True,
            "has_security": True,
            "img": "seed_penthouse.jpg",
        },
        {
            "loc": ("Київська область", "Козин (Конча-Заспа)", "Сосновий бір"),
            "address": "вул. Солов'їна, Козин",
            "deal_type": "sale",
            "property_type": "house",
            "title": "Резиденція в сосновому лісі з infinity-басейном",
            "description": (
                "Приватна архітектурна резиденція на ділянці 30 соток серед вікових сосен. "
                "Панорамне скління Schüco, SPA-зона з сауною та підігрівом басейну, будинок для охорони, "
                "автономне енергозабезпечення та абсолютна приватність."
            ),
            "area_sqm": 520.0,
            "rooms": "6",
            "floor": "2 поверхи",
            "price_usd": 2400000,
            "price_uah": 99600000,
            "has_generator": True,
            "pet_friendly": True,
            "has_security": True,
            "has_pool": True,
            "img": "seed_villa.jpg",
        },
        {
            "loc": ("Одеська область", "Одеса", "Французький бульвар"),
            "address": "Французький бульвар, 60",
            "deal_type": "rent",
            "property_type": "apartment",
            "title": "Дизайнерські апартаменти з видом на море",
            "description": (
                "Стильні апартаменти у клубному будинку на Французькому бульварі. "
                "Італійські меблі, паркет з натурального дуба, преміальна побутова техніка, "
                "підземний паркінг та цілодобовий консьєрж-сервіс."
            ),
            "area_sqm": 136.0,
            "rooms": "3",
            "floor": "11 / 16",
            "price_usd": 3800,
            "price_uah": 157700,
            "has_inverter": True,
            "pet_friendly": False,
            "has_security": True,
            "img": "seed_apartment.jpg",
        },
    ]

    settings.uploads_dir.mkdir(parents=True, exist_ok=True)
    for item in samples:
        state_id, city_id, area_id = loc_ids[item["loc"]]
        img_name = item["img"]
        target_img = settings.uploads_dir / img_name
        bundled_img = SEED_ASSETS_DIR / img_name
        if not target_img.exists() and bundled_img.exists():
            shutil.copy2(bundled_img, target_img)
        media = []
        if target_img.exists():
            media.append({"file_path": img_name, "telegram_file_id": None})
        await db.create_property(
            deal_type=item["deal_type"],
            property_type=item["property_type"],
            state_id=state_id,
            city_id=city_id,
            area_id=area_id,
            address=item.get("address"),
            title=item["title"],
            description=item["description"],
            area_sqm=item["area_sqm"],
            rooms=item["rooms"],
            floor=item["floor"],
            price_usd=item["price_usd"],
            price_uah=item["price_uah"],
            has_generator=item.get("has_generator"),
            has_inverter=item.get("has_inverter"),
            pet_friendly=item.get("pet_friendly"),
            has_security=item.get("has_security"),
            has_pool=item.get("has_pool"),
            media=media,
        )
