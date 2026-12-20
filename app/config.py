import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# ── Database ──────────────────────────────────────────────
BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data" / "platform.db"
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite+aiosqlite:///{DB_PATH}")

# Hosted PostgreSQL URL rewriting
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+asyncpg://", 1)
elif DATABASE_URL.startswith("postgresql://") and "+asyncpg" not in DATABASE_URL:
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+asyncpg://", 1)

# asyncpg expects ssl= instead of sslmode=
DATABASE_URL = DATABASE_URL.replace("sslmode=require", "ssl=require")
DATABASE_URL = DATABASE_URL.replace("sslmode=prefer", "ssl=prefer")

# The platform sets CURSOR_APP_ID wherever the app is published.
IS_PUBLISHED = bool(os.getenv("CURSOR_APP_ID", "").strip())

# ── Yahoo Finance ─────────────────────────────────────────
YAHOO_CACHE_TTL = int(os.getenv("YAHOO_CACHE_TTL", "300"))

# ── Lark / Feishu (optional custom bot webhook) ───────────
LARK_WEBHOOK_URL = os.getenv("LARK_WEBHOOK_URL", "").strip()
LARK_WEBHOOK_SECRET = os.getenv("LARK_WEBHOOK_SECRET", "").strip()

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
