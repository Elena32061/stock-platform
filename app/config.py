import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# ── Database ──────────────────────────────────────────────
BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data" / "platform.db"
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite+aiosqlite:///{DB_PATH}")

# Railway PostgreSQL URL rewriting
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+asyncpg://", 1)
elif DATABASE_URL.startswith("postgresql://") and "+asyncpg" not in DATABASE_URL:
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+asyncpg://", 1)

# ── Yahoo Finance ─────────────────────────────────────────
YAHOO_CACHE_TTL = int(os.getenv("YAHOO_CACHE_TTL", "300"))

# ── Polygon / Massive ────────────────────────────────────
POLYGON_API_KEY = os.getenv("POLYGON_API_KEY", "")
POLYGON_BASE_URL = os.getenv("POLYGON_BASE_URL", "https://api.polygon.io")
POLYGON_CACHE_TTL = int(os.getenv("POLYGON_CACHE_TTL", "300"))

# ── Finnhub ───────────────────────────────────────────────
FINNHUB_API_KEY = os.getenv("FINNHUB_API_KEY", "")
FINNHUB_BASE_URL = "https://finnhub.io/api/v1"

# ── Telegram ──────────────────────────────────────────────
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

# ── Scheduler ─────────────────────────────────────────────
DAILY_UPDATE_HOUR = int(os.getenv("DAILY_UPDATE_HOUR", "6"))
DAILY_UPDATE_MINUTE = int(os.getenv("DAILY_UPDATE_MINUTE", "0"))
BACKFILL_DAYS = int(os.getenv("BACKFILL_DAYS", "300"))

# ── Page performance / caching ────────────────────────────
STOCK_ENRICHMENT_TTL_SECONDS = int(os.getenv("STOCK_ENRICHMENT_TTL_SECONDS", "21600"))
STOCK_ENRICHMENT_YFINANCE_TIMEOUT_SECONDS = float(
    os.getenv("STOCK_ENRICHMENT_YFINANCE_TIMEOUT_SECONDS", "45")
)
QUOTE_REQUEST_TIMEOUT_SECONDS = float(os.getenv("QUOTE_REQUEST_TIMEOUT_SECONDS", "6"))
QUOTE_BATCH_CONCURRENCY = int(os.getenv("QUOTE_BATCH_CONCURRENCY", "6"))
QUOTE_BATCH_TIMEOUT_SECONDS = float(os.getenv("QUOTE_BATCH_TIMEOUT_SECONDS", "6"))
BETA_BATCH_TIMEOUT_SECONDS = float(os.getenv("BETA_BATCH_TIMEOUT_SECONDS", "15"))
BETA_BATCH_CONCURRENCY = int(os.getenv("BETA_BATCH_CONCURRENCY", "6"))
