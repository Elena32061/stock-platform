import os
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from dotenv import load_dotenv

load_dotenv()

# ── Database ──────────────────────────────────────────────
BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data" / "platform.db"
TMP_DB_PATH = Path("/tmp/stock-platform.db")

# The platform sets CURSOR_APP_ID wherever the app is published.
IS_PUBLISHED = bool(os.getenv("CURSOR_APP_ID", "").strip())


def _directory_writable(path: Path) -> bool:
    try:
        path.mkdir(parents=True, exist_ok=True)
        probe = path / ".write_probe"
        probe.write_text("ok")
        probe.unlink()
        return True
    except OSError:
        return False


def sqlite_database_url() -> str:
    if _directory_writable(DB_PATH.parent):
        return f"sqlite+aiosqlite:///{DB_PATH}"
    return f"sqlite+aiosqlite:///{TMP_DB_PATH}"


def normalize_database_url(url: str) -> str:
    raw = (url or "").strip()
    if not raw:
        return sqlite_database_url()

    if raw.startswith("postgres://"):
        raw = "postgresql+asyncpg://" + raw[len("postgres://"):]
    elif raw.startswith("postgresql://") and "+asyncpg" not in raw.split("://", 1)[0]:
        raw = "postgresql+asyncpg://" + raw[len("postgresql://"):]

    parts = urlsplit(raw)
    query = dict(parse_qsl(parts.query, keep_blank_values=True))
    sslmode = query.pop("sslmode", None)
    query.pop("channel_binding", None)
    if sslmode in {"require", "verify-ca", "verify-full"} and "ssl" not in query:
        query["ssl"] = "require"
    elif sslmode == "prefer" and "ssl" not in query:
        query["ssl"] = "prefer"
    elif sslmode == "disable" and "ssl" not in query:
        query["ssl"] = "disable"
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment))


DATABASE_URL = normalize_database_url(os.getenv("DATABASE_URL", ""))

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
