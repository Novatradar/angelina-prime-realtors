from __future__ import annotations

import hmac
import uuid
from pathlib import Path
from typing import Any

from aiogram.types import Update
from fastapi import APIRouter, FastAPI, File, Header, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from app.bot.helpers import notify_admins_of_inquiry, refresh_channel_member_count
from app.config import Settings
from app.database import Database
from app.exchange import fetch_live_usd_uah_rate
from app.texts import (
    DEAL_LABELS,
    PROPERTY_TYPE_LABELS,
    STATUS_LABELS,
    format_bio_text,
    format_number,
    format_property_caption,
    format_uah,
    format_usd,
)

WEB_DIR = Path(__file__).resolve().parent
TEMPLATES = Jinja2Templates(directory=str(WEB_DIR / "templates"))


class InquiryPayload(BaseModel):
    property_id: int | None = None
    full_name: str = Field(..., min_length=1, max_length=120)
    contact_info: str = Field(..., min_length=2, max_length=180)
    note: str | None = Field(default=None, max_length=1000)


class PreviewPropertyPayload(BaseModel):
    deal_type: str
    property_type: str
    state_id: int
    city_id: int
    area_id: int
    address: str | None = Field(default=None, max_length=200)
    title: str = Field(..., min_length=2, max_length=160)
    description: str = Field(..., min_length=2, max_length=4000)
    area_sqm: float = Field(..., gt=0)
    rooms: str | None = None
    floor: str | None = None
    price_usd: int = Field(..., gt=0)
    price_uah: int = Field(..., gt=0)
    contact_telegram: str | None = Field(default=None, max_length=120)
    contact_phone: str | None = Field(default=None, max_length=120)
    has_generator: bool | None = None
    has_inverter: bool | None = None
    pet_friendly: bool | None = None
    has_security: bool | None = None
    has_pool: bool | None = None
    media_paths: list[str] = Field(default_factory=list)


class PreviewPropertyUpdatePayload(BaseModel):
    status: str | None = None
    price_usd: int | None = Field(default=None, gt=0)
    price_uah: int | None = Field(default=None, gt=0)


class PreviewBioPayload(BaseModel):
    field: str
    value: str = Field(..., min_length=1, max_length=2000)


class PreviewLocationPayload(BaseModel):
    kind: str
    name: str = Field(..., min_length=2, max_length=120)
    parent_id: int | None = None


def _enrich_property(prop: dict[str, Any]) -> dict[str, Any]:
    enriched = dict(prop)
    enriched["deal_label"] = DEAL_LABELS.get(prop["deal_type"], prop["deal_type"])
    enriched["property_type_label"] = PROPERTY_TYPE_LABELS.get(prop["property_type"], prop["property_type"])
    enriched["status_label"] = STATUS_LABELS.get(prop["status"], prop["status"])
    enriched["price_usd_formatted"] = format_usd(prop["price_usd"])
    enriched["price_uah_formatted"] = format_uah(prop["price_uah"])
    enriched["area_formatted"] = format_number(prop["area_sqm"])
    enriched["media_urls"] = [f"/uploads/{m['file_path']}" for m in prop.get("media", [])]
    return enriched


def create_web_app(db: Database, settings: Settings, bot_holder: dict[str, Any] | None = None) -> FastAPI:
    app = FastAPI(title="Angelina • PrimeRealtors", docs_url=None, redoc_url=None)
    try:
        settings.uploads_dir.mkdir(parents=True, exist_ok=True)
    except OSError:
        Path("/tmp/prime_realtors/uploads").mkdir(parents=True, exist_ok=True)
    static_dir = WEB_DIR / "static"
    if static_dir.is_dir():
        app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    router = APIRouter()

    @router.get("/uploads/{file_path:path}")
    async def serve_upload(file_path: str) -> FileResponse:
        uploads_root = settings.uploads_dir.resolve()
        candidate = (uploads_root / file_path).resolve()
        try:
            candidate.relative_to(uploads_root)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail="Файл не знайдено") from exc

        if candidate.is_file():
            return FileResponse(candidate)

        seed_candidate = Path(__file__).resolve().parent.parent / "seed_assets" / candidate.name
        if seed_candidate.is_file():
            return FileResponse(seed_candidate)

        file_id = await db.get_media_by_file_path(file_path)
        bot = (bot_holder or {}).get("bot")
        if file_id and bot is not None:
            try:
                tg_file = await bot.get_file(file_id)
                if tg_file.file_path:
                    candidate.parent.mkdir(parents=True, exist_ok=True)
                    await bot.download_file(tg_file.file_path, destination=candidate)
                    if candidate.is_file():
                        return FileResponse(candidate)
            except Exception:
                pass

        raise HTTPException(status_code=404, detail="Файл не знайдено")

    @router.post("/telegram/webhook")
    async def telegram_webhook(
        request: Request,
        x_telegram_bot_api_secret_token: str | None = Header(default=None),
    ) -> dict[str, bool]:
        holder = bot_holder or {}
        bot = holder.get("bot")
        dp = holder.get("dp")
        expected_secret = str(holder.get("webhook_secret") or "")
        if bot is None or dp is None or not expected_secret:
            raise HTTPException(status_code=503, detail="Webhook не налаштовано")
        if not x_telegram_bot_api_secret_token or not hmac.compare_digest(
            x_telegram_bot_api_secret_token, expected_secret
        ):
            raise HTTPException(status_code=403, detail="Forbidden")
        payload = await request.json()
        update = Update.model_validate(payload, context={"bot": bot})
        await dp.feed_webhook_update(bot, update)
        return {"ok": True}

    @router.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @router.get("/api/setup-webhook")
    async def setup_webhook(request: Request) -> dict[str, Any]:
        holder = bot_holder or {}
        bot = holder.get("bot")
        dp = holder.get("dp")
        if bot is None or dp is None or not settings.bot_token:
            raise HTTPException(status_code=503, detail="BOT_TOKEN не налаштовано")
        base_url = settings.public_url if settings.public_url.startswith("https://") else str(request.base_url).rstrip("/")
        if not base_url.startswith("https://"):
            return {"ok": False, "detail": "Webhook потребує HTTPS URL"}
        from app.bot.runner import derive_webhook_secret, register_bot_webhook

        secret = derive_webhook_secret(settings.bot_token)
        holder["webhook_secret"] = secret
        webhook_url = f"{base_url}/telegram/webhook"
        await register_bot_webhook(bot, dp, db, settings, webhook_url_override=webhook_url)
        return {"ok": True, "webhook_url": webhook_url}

    @router.get("/", response_class=HTMLResponse)
    async def index(request: Request) -> HTMLResponse:
        profile = await db.get_profile()
        locations = await db.get_locations_tree()
        raw_props = await db.list_properties(include_inactive=False, limit=100)
        properties = [_enrich_property(p) for p in raw_props]
        return TEMPLATES.TemplateResponse(
            request=request,
            name="index.html",
            context={
                "profile": profile,
                "locations": locations,
                "properties": properties,
                "bot_username": (bot_holder or {}).get("username", ""),
            },
        )

    @router.get("/property/{prop_id}", response_class=HTMLResponse)
    async def property_detail(request: Request, prop_id: int) -> HTMLResponse:
        raw_prop = await db.get_property(prop_id)
        if not raw_prop:
            raise HTTPException(status_code=404, detail="Об'єкт не знайдено")
        raw_prop["views_count"] = await db.increment_property_views(prop_id)
        profile = await db.get_profile()
        return TEMPLATES.TemplateResponse(
            request=request,
            name="property.html",
            context={
                "profile": profile,
                "prop": _enrich_property(raw_prop),
                "bot_username": (bot_holder or {}).get("username", ""),
            },
        )

    @router.get("/preview", response_class=HTMLResponse)
    async def preview_page(request: Request) -> HTMLResponse:
        profile = await db.get_profile()
        locations = await db.get_locations_tree()
        rate, rate_source = await fetch_live_usd_uah_rate(db, settings)
        return TEMPLATES.TemplateResponse(
            request=request,
            name="preview.html",
            context={
                "profile": profile,
                "locations": locations,
                "rate": rate,
                "rate_source": rate_source,
            },
        )

    @router.get("/api/exchange-rate")
    async def api_exchange_rate() -> dict[str, Any]:
        rate, source = await fetch_live_usd_uah_rate(db, settings)
        return {"rate": rate, "source": source}

    @router.get("/api/bio")
    async def api_bio() -> dict[str, Any]:
        profile = await db.get_profile()
        return {
            **profile,
            "telegram_html": format_bio_text(profile),
        }

    @router.get("/api/locations")
    async def api_locations() -> list[dict[str, Any]]:
        return await db.get_locations_tree()

    @router.get("/api/stats")
    async def api_stats() -> dict[str, Any]:
        bot = (bot_holder or {}).get("bot")
        channel_members = await refresh_channel_member_count(bot, db, settings)
        active = await db.list_properties(include_inactive=False, limit=500)
        all_props = await db.list_properties(include_inactive=True, limit=500)
        return {
            "active_count": len(active),
            "total_count": len(all_props),
            "total_views": await db.get_total_views(),
            "channel_members_count": channel_members,
            "vip_subscribers": await db.count_active_subscribers(),
        }

    @router.get("/api/properties")
    async def api_properties(
        deal_type: str | None = None,
        property_type: str | None = None,
        state_id: int | None = None,
        city_id: int | None = None,
        area_id: int | None = None,
        include_inactive: bool = False,
    ) -> list[dict[str, Any]]:
        rows = await db.list_properties(
            deal_type=deal_type or None,
            property_type=property_type or None,
            state_id=state_id,
            city_id=city_id,
            area_id=area_id,
            include_inactive=include_inactive,
            limit=100,
        )
        profile = await db.get_profile()
        enriched = []
        for r in rows:
            item = _enrich_property(r)
            item["telegram_caption"] = format_property_caption(r, profile=profile)
            enriched.append(item)
        return enriched

    @router.post("/api/preview/upload")
    async def api_preview_upload(file: UploadFile = File(...)) -> dict[str, str]:
        ext = Path(file.filename or "photo.jpg").suffix.lower()
        if ext not in {".jpg", ".jpeg", ".png", ".webp"}:
            raise HTTPException(status_code=400, detail="Підтримуються лише JPG, PNG або WEBP")
        content = await file.read()
        if len(content) > 10 * 1024 * 1024:
            raise HTTPException(status_code=400, detail="Файл завеликий (макс. 10 МБ)")
        settings.uploads_dir.mkdir(parents=True, exist_ok=True)
        filename = f"preview_{uuid.uuid4().hex[:12]}{ext}"
        (settings.uploads_dir / filename).write_bytes(content)
        return {"file_path": filename, "url": f"/uploads/{filename}"}

    @router.post("/api/preview/location")
    async def api_preview_location(payload: PreviewLocationPayload) -> dict[str, Any]:
        if payload.kind == "state":
            loc_id = await db.get_or_create_state(payload.name)
        elif payload.kind == "city" and payload.parent_id:
            loc_id = await db.get_or_create_city(payload.parent_id, payload.name)
        elif payload.kind == "area" and payload.parent_id:
            loc_id = await db.get_or_create_area(payload.parent_id, payload.name)
        else:
            raise HTTPException(status_code=400, detail="Некоректна локація")
        return {"id": loc_id, "name": payload.name.strip(), "tree": await db.get_locations_tree()}

    @router.post("/api/preview/property")
    async def api_preview_create_property(payload: PreviewPropertyPayload) -> dict[str, Any]:
        media = [{"file_path": p, "telegram_file_id": None} for p in payload.media_paths]
        prop_id = await db.create_property(
            deal_type=payload.deal_type,
            property_type=payload.property_type,
            state_id=payload.state_id,
            city_id=payload.city_id,
            area_id=payload.area_id,
            address=payload.address,
            title=payload.title,
            description=payload.description,
            area_sqm=payload.area_sqm,
            rooms=payload.rooms,
            floor=payload.floor,
            price_usd=payload.price_usd,
            price_uah=payload.price_uah,
            contact_telegram=payload.contact_telegram,
            contact_phone=payload.contact_phone,
            has_generator=payload.has_generator,
            has_inverter=payload.has_inverter,
            pet_friendly=payload.pet_friendly,
            has_security=payload.has_security,
            has_pool=payload.has_pool,
            media=media,
        )
        prop = await db.get_property(prop_id)
        if not prop:
            raise HTTPException(status_code=500, detail="Не вдалося створити об'єкт")
        profile = await db.get_profile()
        item = _enrich_property(prop)
        item["telegram_caption"] = format_property_caption(prop, profile=profile)
        return item

    @router.post("/api/preview/property/{prop_id}/view")
    async def api_preview_record_view(prop_id: int) -> dict[str, int]:
        views = await db.increment_property_views(prop_id)
        return {"id": prop_id, "views_count": views}

    @router.patch("/api/preview/property/{prop_id}")
    async def api_preview_update_property(prop_id: int, payload: PreviewPropertyUpdatePayload) -> dict[str, Any]:
        if payload.status in {"active", "sold", "rented"}:
            await db.update_property_status(prop_id, payload.status)
        if payload.price_usd and payload.price_uah:
            await db.update_property_price(prop_id, payload.price_usd, payload.price_uah)
        prop = await db.get_property(prop_id)
        if not prop:
            raise HTTPException(status_code=404, detail="Об'єкт не знайдено")
        item = _enrich_property(prop)
        item["telegram_caption"] = format_property_caption(prop)
        return item

    @router.delete("/api/preview/property/{prop_id}")
    async def api_preview_delete_property(prop_id: int) -> dict[str, bool]:
        media_paths = await db.delete_property(prop_id)
        for rel in media_paths:
            if rel.startswith("seed_"):
                continue
            p = settings.uploads_dir / rel
            if p.exists():
                p.unlink(missing_ok=True)
        return {"ok": True}

    @router.post("/api/preview/bio")
    async def api_preview_update_bio(payload: PreviewBioPayload) -> dict[str, Any]:
        allowed = {
            "brand_name",
            "tagline",
            "bio_text",
            "experience_years",
            "deals_highlight",
            "telegram_handle",
            "phone",
            "instagram",
            "office_address",
            "support_contact",
            "channel_members_count",
            "portrait_path",
            "usd_uah_rate",
        }
        if payload.field not in allowed:
            raise HTTPException(status_code=400, detail="Поле не підтримується")
        await db.set_profile_field(payload.field, payload.value.strip())
        profile = await db.get_profile()
        return {**profile, "telegram_html": format_bio_text(profile)}

    @router.post("/api/inquiries")
    async def api_create_inquiry(payload: InquiryPayload) -> dict[str, Any]:
        prop = await db.get_property(payload.property_id) if payload.property_id else None
        inq_id = await db.create_inquiry(
            property_id=payload.property_id,
            user_id=None,
            username=None,
            full_name=payload.full_name.strip(),
            contact_info=payload.contact_info.strip(),
            note=payload.note.strip() if payload.note else None,
        )
        bot = (bot_holder or {}).get("bot")
        await notify_admins_of_inquiry(
            bot,
            settings,
            full_name=payload.full_name.strip(),
            username=None,
            contact_info=payload.contact_info.strip(),
            note=payload.note.strip() if payload.note else None,
            prop=prop,
            source_label="Веб-сторінка",
        )
        return {"ok": True, "id": inq_id}

    app.include_router(router)
    return app
