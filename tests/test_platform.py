from __future__ import annotations

from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from aiogram.fsm.storage.base import StorageKey

from app.bot.keyboards import (
    admin_menu_keyboard,
    deal_type_keyboard,
    main_menu_keyboard,
    property_card_keyboard,
    property_type_keyboard,
)
from app.bot.runner import create_bot_and_dispatcher, derive_webhook_secret
from app.bot.storage import DatabaseFSMStorage
from app.config import Settings, load_settings
from app.database import Database, _normalize_pg_url, _pg_sql
from app.exchange import parse_open_er_usd_rate, parse_privatbank_usd_rate
from app.seed import seed_initial_data
from app.texts import build_share_url, format_bio_text, format_property_caption, format_uah, format_usd
from app.web.routes import create_web_app


def _make_settings(tmp_path: Path) -> Settings:
    return Settings(
        bot_token="",
        admin_ids={1001},
        channel_id="",
        public_url="http://localhost:8000",
        default_usd_uah_rate=41.5,
        db_path=tmp_path / "test.db",
        uploads_dir=tmp_path / "uploads",
        host="127.0.0.1",
        port=8000,
    )


@pytest.mark.asyncio
async def test_seed_locations_and_filtering(tmp_path: Path) -> None:
    settings = _make_settings(tmp_path)
    db = Database(settings.db_path)
    await db.init_db()
    await seed_initial_data(db, settings, include_sample_properties=True)

    states = await db.list_states()
    assert len(states) >= 4
    # Bundled seed photos are copied into fresh uploads_dir (e.g. Render persistent disk)
    assert (settings.uploads_dir / "seed_penthouse.jpg").exists()
    assert (settings.uploads_dir / "seed_villa.jpg").exists()
    assert (settings.uploads_dir / "seed_apartment.jpg").exists()

    # Add a parking spot and storage unit and verify filtering
    kyiv_state = next(s for s in states if "Київська" in s["name"])
    cities = await db.list_cities(kyiv_state["id"])
    kyiv_city = next(c for c in cities if c["name"] == "Київ")
    areas = await db.list_areas(kyiv_city["id"])
    pechersk = next(a for a in areas if a["name"] == "Печерський")

    parking_id = await db.create_property(
        deal_type="sale",
        property_type="parking",
        state_id=kyiv_state["id"],
        city_id=kyiv_city["id"],
        area_id=pechersk["id"],
        title="Підземний VIP-паркінг у PecherSKY",
        description="Два суміжних машиномісця біля ліфта з зарядною станцією.",
        area_sqm=36.0,
        rooms=None,
        floor="-2",
        price_usd=95000,
        price_uah=3942500,
        media=[],
    )
    storage_id = await db.create_property(
        deal_type="rent",
        property_type="storage",
        state_id=kyiv_state["id"],
        city_id=kyiv_city["id"],
        area_id=pechersk["id"],
        title="Келер-комора з клімат-контролем",
        description="Суха комора з охороною та цілодобовим доступом.",
        area_sqm=14.5,
        rooms=None,
        floor="-1",
        price_usd=450,
        price_uah=18675,
        media=[],
    )

    parkings = await db.list_properties(property_type="parking", area_id=pechersk["id"])
    assert [p["id"] for p in parkings] == [parking_id]

    storages = await db.list_properties(deal_type="rent", property_type="storage")
    assert [p["id"] for p in storages] == [storage_id]

    # Mark parking sold and verify it hides from active search
    await db.update_property_status(parking_id, "sold")
    active_parkings = await db.list_properties(property_type="parking", include_inactive=False)
    assert active_parkings == []
    all_parkings = await db.list_properties(property_type="parking", include_inactive=True)
    assert len(all_parkings) == 1

    # Update price
    await db.update_property_price(storage_id, 500, 20750)
    updated = await db.get_property(storage_id)
    assert updated is not None
    assert updated["price_usd"] == 500
    assert updated["price_uah"] == 20750


@pytest.mark.asyncio
async def test_bio_and_vip_subscribers(tmp_path: Path) -> None:
    settings = _make_settings(tmp_path)
    db = Database(settings.db_path)
    await db.init_db()
    await seed_initial_data(db, settings, include_sample_properties=True)

    profile = await db.get_profile()
    assert "Angelina" in profile["brand_name"]

    await db.set_profile_field("bio_text", "Оновлене біо <VIP> & ексклюзив")
    updated = await db.get_profile()
    rendered_bio = format_bio_text(updated)
    assert "&lt;VIP&gt; &amp; ексклюзив" in rendered_bio

    assert await db.is_subscriber(555) is False
    await db.set_subscriber(555, "vip_client", "Іван", True)
    assert await db.is_subscriber(555) is True
    assert await db.list_active_subscribers() == [555]
    await db.set_subscriber(555, "vip_client", "Іван", False)
    assert await db.is_subscriber(555) is False


@pytest.mark.asyncio
async def test_web_app_endpoints(tmp_path: Path) -> None:
    settings = _make_settings(tmp_path)
    db = Database(settings.db_path)
    await db.init_db()
    await seed_initial_data(db, settings, include_sample_properties=True)

    app = create_web_app(db, settings)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        health = await client.get("/health")
        assert health.status_code == 200
        assert health.json() == {"status": "ok"}

        home = await client.get("/")
        assert home.status_code == 200
        assert "Angelina" in home.text
        assert "Офіси" in home.text
        assert "Паркінг" in home.text
        assert "Комори" in home.text

        props_resp = await client.get("/api/properties", params={"deal_type": "sale"})
        assert props_resp.status_code == 200
        props = props_resp.json()
        assert len(props) >= 2
        first_id = props[0]["id"]

        detail = await client.get(f"/property/{first_id}")
        assert detail.status_code == 200
        assert props[0]["title"] in detail.text

        inq = await client.post(
            "/api/inquiries",
            json={
                "property_id": first_id,
                "full_name": "Олександр",
                "contact_info": "+380671112233",
                "note": "Завтра о 16:00",
            },
        )
        assert inq.status_code == 200
        assert inq.json()["ok"] is True

        # Interactive Telegram phone simulator page + CRUD API
        preview_page = await client.get("/preview")
        assert preview_page.status_code == 200
        assert "Angelina Admin (/admin)" in preview_page.text

        locs = (await client.get("/api/locations")).json()
        s0 = locs[0]
        c0 = s0["cities"][0]
        a0 = c0["areas"][0]

        created_resp = await client.post(
            "/api/preview/property",
            json={
                "deal_type": "sale",
                "property_type": "house",
                "state_id": s0["id"],
                "city_id": c0["id"],
                "area_id": a0["id"],
                "address": "вул. Шовковична, 12",
                "title": "Тестова резиденція з генератором",
                "description": "Преміальний будинок із закритою територією.",
                "area_sqm": 320.0,
                "floor": "2 поверхи",
                "price_usd": 980000,
                "price_uah": 40670000,
                "contact_telegram": "@PartnerAgent",
                "contact_phone": "+380501234567",
                "has_generator": True,
                "pet_friendly": False,
                "has_security": True,
                "has_pool": True,
                "media_paths": [],
            },
        )
        assert created_resp.status_code == 200
        created = created_resp.json()
        assert created["title"] == "Тестова резиденція з генератором"
        assert f"#{created['id']}" in created["telegram_caption"]
        assert "вул. Шовковична, 12" in created["telegram_caption"]
        assert "Генератор:</b> ✅" in created["telegram_caption"]
        assert "Басейн:</b> ✅" in created["telegram_caption"]
        assert "Охорона:</b> ✅" in created["telegram_caption"]
        assert "З тваринами" not in created["telegram_caption"]
        assert "❌" not in created["telegram_caption"]
        assert "@PartnerAgent" in created["telegram_caption"]
        assert "+380501234567" in created["telegram_caption"]
        assert "$980 000" in created["telegram_caption"]

        view_resp = await client.post(f"/api/preview/property/{created['id']}/view")
        assert view_resp.status_code == 200
        assert view_resp.json()["views_count"] == 1

        stats_resp = await client.get("/api/stats")
        assert stats_resp.status_code == 200
        assert stats_resp.json()["total_views"] >= 1
        assert "channel_members_count" in stats_resp.json()

        bio_resp = await client.post(
            "/api/preview/bio",
            json={"field": "tagline", "value": "Елітна нерухомість • Київ"},
        )
        assert bio_resp.status_code == 200
        assert bio_resp.json()["tagline"] == "Елітна нерухомість • Київ"

        office_resp = await client.post(
            "/api/preview/property",
            json={
                "deal_type": "rent",
                "property_type": "office",
                "state_id": s0["id"],
                "city_id": c0["id"],
                "area_id": a0["id"],
                "title": "Представницький офіс у центрі",
                "description": "Офісний простір класу А з генератором.",
                "area_sqm": 210.0,
                "floor": "10",
                "price_usd": 6500,
                "price_uah": 296700,
                "has_generator": True,
                "media_paths": [],
            },
        )
        assert office_resp.status_code == 200
        office_item = office_resp.json()
        assert office_item["property_type"] == "office"
        office_filter = (await client.get("/api/properties", params={"property_type": "office"})).json()
        assert any(o["id"] == office_item["id"] for o in office_filter)
        await client.delete(f"/api/preview/property/{office_item['id']}")

        del_resp = await client.delete(f"/api/preview/property/{created['id']}")
        assert del_resp.status_code == 200
        assert del_resp.json()["ok"] is True

        rate_resp = await client.get("/api/exchange-rate")
        assert rate_resp.status_code == 200
        assert rate_resp.json()["rate"] > 0

    assert parse_privatbank_usd_rate([{"ccy": "USD", "base_ccy": "UAH", "sale": "45.65000"}]) == 45.65
    assert parse_open_er_usd_rate({"rates": {"UAH": 45.2}}) == 45.2


def test_formatting_and_keyboards() -> None:
    assert format_usd(1250000) == "$1 250 000"
    assert format_uah(51875000) == "51 875 000 ₴"

    caption = format_property_caption(
        {
            "deal_type": "sale",
            "property_type": "apartment",
            "state_name": "Київська область",
            "city_name": "Київ",
            "area_name": "Липки",
            "title": "Пентхаус <Lux>",
            "description": "Вид на Дніпро & парк",
            "area_sqm": 200.0,
            "rooms": "4",
            "floor": "18",
            "price_usd": 900000,
            "price_uah": 37350000,
            "status": "active",
        }
    )
    assert "Пентхаус &lt;Lux&gt;" in caption
    assert "Вид на Дніпро &amp; парк" in caption
    assert "$900 000" in caption
    assert "37 350 000 ₴" in caption

    # Ensure Ukrainian keyboards & share URLs build cleanly
    assert main_menu_keyboard(False, True, None).inline_keyboard
    assert deal_type_keyboard().inline_keyboard
    assert property_type_keyboard().inline_keyboard
    assert admin_menu_keyboard().inline_keyboard
    share = build_share_url(
        {"id": 7, "title": "Пентхаус", "deal_type": "sale", "price_usd": 500000, "price_uah": 22800000, "city_name": "Київ", "area_name": "Липки"},
        bot_username="AngelinaPrimeBot",
    )
    assert share.startswith("https://t.me/share/url?")
    assert property_card_keyboard(7, 0, 1, share_url=share).inline_keyboard


@pytest.mark.asyncio
async def test_bot_and_dispatcher_wiring(tmp_path: Path) -> None:
    settings = Settings(
        bot_token="123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11",
        admin_ids={1001},
        channel_id="",
        public_url="http://localhost:8000",
        default_usd_uah_rate=41.5,
        db_path=tmp_path / "bot_test.db",
        uploads_dir=tmp_path / "uploads",
        host="127.0.0.1",
        port=8000,
    )
    db = Database(settings.db_path)
    await db.init_db()
    bot, dp = create_bot_and_dispatcher(db, settings)
    secret = derive_webhook_secret(settings.bot_token)
    app = create_web_app(
        db,
        settings,
        bot_holder={"bot": bot, "dp": dp, "webhook_secret": secret},
    )
    try:
        assert dp.sub_routers
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            bad_wh = await client.post("/telegram/webhook", json={"update_id": 1})
            assert bad_wh.status_code == 403

            seed_img = await client.get("/uploads/seed_apartment.jpg")
            assert seed_img.status_code == 200

            trav = await client.get("/uploads/..%2F.env")
            assert trav.status_code == 404
    finally:
        await bot.session.close()


def test_render_external_url_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PUBLIC_URL", "")
    monkeypatch.setenv("RENDER_EXTERNAL_URL", "https://angelina-prime-realtors.onrender.com/")
    settings = load_settings()
    assert settings.public_url == "https://angelina-prime-realtors.onrender.com"


def test_postgres_sql_helpers() -> None:
    assert _normalize_pg_url("postgres://u:p@h/db?sslmode=require&channel_binding=require") == (
        "postgresql://u:p@h/db?sslmode=require"
    )
    assert _pg_sql("SELECT * FROM t WHERE a = ? AND b = '?' AND c = ?") == (
        "SELECT * FROM t WHERE a = $1 AND b = '?' AND c = $2"
    )
    assert len(derive_webhook_secret("123456:ABC")) == 32


def test_vercel_env_detection(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PUBLIC_URL", "")
    monkeypatch.setenv("RENDER_EXTERNAL_URL", "")
    monkeypatch.setenv("UPLOADS_DIR", "")
    monkeypatch.setenv("DB_PATH", "")
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("VERCEL_PROJECT_PRODUCTION_URL", "angelina-prime.vercel.app")
    settings = load_settings()
    assert settings.public_url == "https://angelina-prime.vercel.app"
    assert str(settings.uploads_dir) == "/tmp/prime_realtors/uploads"


@pytest.mark.asyncio
async def test_database_fsm_storage_persistence(tmp_path: Path) -> None:
    db = Database(tmp_path / "fsm.db")
    await db.init_db()
    storage = DatabaseFSMStorage(db)
    key = StorageKey(bot_id=1, chat_id=42, user_id=42)

    assert await storage.get_state(key) is None
    assert await storage.get_data(key) == {}

    await storage.set_state(key, "AddPropertyFSM:title")
    await storage.set_data(key, {"deal_type": "sale", "price_usd": 500000})

    # Fresh storage instance reading same DB (simulates new serverless invocation)
    storage2 = DatabaseFSMStorage(db)
    assert await storage2.get_state(key) == "AddPropertyFSM:title"
    assert await storage2.get_data(key) == {"deal_type": "sale", "price_usd": 500000}

    await storage2.set_state(key, None)
    await storage2.set_data(key, {})
    assert await storage.get_state(key) is None
    assert await storage.get_data(key) == {}
