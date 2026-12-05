from __future__ import annotations

import logging
import time

import httpx

from app.config import Settings
from app.database import Database

logger = logging.getLogger(__name__)

_CACHE_TTL_SECONDS = 1800  # 30 minutes
_cache: dict[str, float | str] = {"ts": 0.0, "rate": 0.0, "source": ""}


def parse_privatbank_usd_rate(data: object) -> float | None:
    if not isinstance(data, list):
        return None
    for entry in data:
        if isinstance(entry, dict) and entry.get("ccy") == "USD" and entry.get("base_ccy") == "UAH":
            raw = entry.get("sale") or entry.get("buy")
            try:
                val = float(str(raw))
                return val if val > 0 else None
            except (TypeError, ValueError):
                return None
    return None


def parse_open_er_usd_rate(data: object) -> float | None:
    if not isinstance(data, dict):
        return None
    rates = data.get("rates")
    if not isinstance(rates, dict):
        return None
    raw = rates.get("UAH")
    try:
        val = float(str(raw))
        return val if val > 0 else None
    except (TypeError, ValueError):
        return None


async def fetch_live_usd_uah_rate(
    db: Database,
    settings: Settings,
    *,
    force_refresh: bool = False,
) -> tuple[float, str]:
    now = time.monotonic()
    cached_rate = float(_cache.get("rate") or 0.0)
    cached_ts = float(_cache.get("ts") or 0.0)
    if not force_refresh and cached_rate > 0 and (now - cached_ts) < _CACHE_TTL_SECONDS:
        return cached_rate, str(_cache.get("source") or "live")

    rate: float | None = None
    source = ""

    try:
        async with httpx.AsyncClient(timeout=3.0, follow_redirects=True) as client:
            resp = await client.get("https://api.privatbank.ua/p24api/pubinfo?exchange&coursid=5")
            if resp.status_code == 200:
                rate = parse_privatbank_usd_rate(resp.json())
                if rate:
                    source = "PrivatBank live"

            if not rate:
                resp2 = await client.get("https://open.er-api.com/v6/latest/USD")
                if resp2.status_code == 200:
                    rate = parse_open_er_usd_rate(resp2.json())
                    if rate:
                        source = "Market live"
    except Exception as exc:
        logger.warning("Live USD/UAH fetch failed, using saved fallback: %s", exc)

    if rate:
        _cache["ts"] = now
        _cache["rate"] = rate
        _cache["source"] = source
        await db.set_profile_field("usd_uah_rate", f"{rate:.2f}")
        return rate, source

    fallback = await db.get_usd_uah_rate(settings.default_usd_uah_rate)
    return fallback, "збережений курс"
