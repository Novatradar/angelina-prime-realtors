from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _parse_admin_ids(raw: str) -> set[int]:
    ids: set[int] = set()
    for part in raw.split(","):
        cleaned = part.strip()
        if cleaned.lstrip("-").isdigit():
            ids.add(int(cleaned))
    return ids


def _resolve_path(raw: str, default: Path) -> Path:
    if not raw:
        return default
    candidate = Path(raw)
    return candidate if candidate.is_absolute() else (BASE_DIR / candidate)


@dataclass(frozen=True)
class Settings:
    bot_token: str
    admin_ids: set[int]
    channel_id: str
    public_url: str
    default_usd_uah_rate: float
    db_path: Path
    uploads_dir: Path
    host: str
    port: int
    database_url: str = ""


def load_settings() -> Settings:
    return Settings(
        bot_token=os.getenv("BOT_TOKEN", "").strip(),
        admin_ids=_parse_admin_ids(os.getenv("ADMIN_TELEGRAM_IDS", "")),
        channel_id=os.getenv("CHANNEL_ID", "").strip(),
        public_url=(
            os.getenv("PUBLIC_URL", "").strip()
            or os.getenv("RENDER_EXTERNAL_URL", "").strip()
            or "http://localhost:8000"
        ).rstrip("/"),
        default_usd_uah_rate=float(os.getenv("DEFAULT_USD_UAH_RATE", "41.5")),
        db_path=_resolve_path(os.getenv("DB_PATH", ""), BASE_DIR / "data" / "prime_realtors.db"),
        uploads_dir=_resolve_path(os.getenv("UPLOADS_DIR", ""), BASE_DIR / "data" / "uploads"),
        host=os.getenv("HOST", "0.0.0.0"),
        port=int(os.getenv("PORT", "8000")),
        database_url=os.getenv("DATABASE_URL", "").strip(),
    )
