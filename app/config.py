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


def _detect_public_url() -> str:
    explicit = os.getenv("PUBLIC_URL", "").strip()
    if explicit:
        return explicit.rstrip("/")
    render_url = os.getenv("RENDER_EXTERNAL_URL", "").strip()
    if render_url:
        return render_url.rstrip("/")
    vercel_prod = os.getenv("VERCEL_PROJECT_PRODUCTION_URL", "").strip()
    if vercel_prod:
        return f"https://{vercel_prod}".rstrip("/")
    vercel_url = os.getenv("VERCEL_URL", "").strip()
    if vercel_url:
        return f"https://{vercel_url}".rstrip("/")
    return "http://localhost:8000"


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
    is_serverless = bool(
        os.getenv("VERCEL", "").strip()
        or os.getenv("VERCEL_ENV", "").strip()
        or os.getenv("AWS_LAMBDA_FUNCTION_NAME", "").strip()
        or not os.access(BASE_DIR, os.W_OK)
    )
    default_data_root = Path("/tmp/prime_realtors") if is_serverless else (BASE_DIR / "data")
    return Settings(
        bot_token=os.getenv("BOT_TOKEN", "").strip(),
        admin_ids=_parse_admin_ids(os.getenv("ADMIN_TELEGRAM_IDS", "")),
        channel_id=os.getenv("CHANNEL_ID", "").strip(),
        public_url=_detect_public_url(),
        default_usd_uah_rate=float(os.getenv("DEFAULT_USD_UAH_RATE", "41.5")),
        db_path=_resolve_path(os.getenv("DB_PATH", ""), default_data_root / "prime_realtors.db"),
        uploads_dir=_resolve_path(os.getenv("UPLOADS_DIR", ""), default_data_root / "uploads"),
        host=os.getenv("HOST", "0.0.0.0"),
        port=int(os.getenv("PORT", "8000")),
        database_url=os.getenv("DATABASE_URL", "").strip(),
    )
