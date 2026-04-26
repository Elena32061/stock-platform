"""
Merged scheduler: alert checking (from 长线股票) + daily data sync (from stock-tracker).
"""
from __future__ import annotations
import logging
from datetime import date, datetime, timedelta, timezone
from sqlalchemy import select
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.database import async_session
from app.models import Alert, Stock, DailyPrice, News, AnalystRating, InsiderTransaction
from app.services import market, telegram, polygon, finnhub
from app.config import BACKFILL_DAYS, DAILY_UPDATE_HOUR, DAILY_UPDATE_MINUTE

try:
    from deep_translator import GoogleTranslator
    _translator = GoogleTranslator(source='en', target='zh-CN')
except ImportError:
    _translator = None

logger = logging.getLogger(__name__)
scheduler = AsyncIOScheduler()

US_EASTERN = timezone(timedelta(hours=-4))


# ═══════════════════════════════════════════════════════════
# Alert Checking (from 长线股票)
# ═══════════════════════════════════════════════════════════

def is_market_hours() -> bool:
    """Check if US stock market is likely open."""
    now_et = datetime.now(US_EASTERN)
    if now_et.weekday() >= 5:
        return False
    hour = now_et.hour
    minute = now_et.minute
    if hour < 9:
        return False
    if hour > 16 or (hour == 16 and minute > 30):
        return False
    return True


async def check_alerts():
    """Check all active alerts against current prices."""
    if not is_market_hours():
        return

    async with async_session() as session:
        result = await session.execute(
            select(Alert).where(Alert.active == True)  # noqa: E712
        )
        alerts = result.scalars().all()

    if not alerts:
        return

    tickers = set(a.ticker for a in alerts)
    quotes: dict[str, dict] = {}
    for ticker in tickers:
        try:
            q = await market.fetch_quote(ticker)
            if q and q.get("price"):
                quotes[ticker] = q
        except Exception:
            continue

    now = datetime.utcnow()

    async with async_session() as session:
        for alert in alerts:
            quote = quotes.get(alert.ticker)
            if not quote:
                continue

            price = quote["price"]
            triggered = False

            if alert.direction == "above" and price >= alert.target_price:
                triggered = True
            elif alert.direction == "below" and price <= alert.target_price:
                triggered = True

            if not triggered:
                continue

            if alert.last_triggered and (now - alert.last_triggered).total_seconds() < 86400:
                continue

            sent = await telegram.send_price_alert(
                ticker=alert.ticker,
                current_price=price,
                change_pct=quote.get("changePct"),
                direction=alert.direction,
                target_price=alert.target_price,
                message=alert.message,
            )

            if sent:
                alert.last_triggered = now
                session.add(alert)

        await session.commit()


# ═══════════════════════════════════════════════════════════
# Data Sync (from stock-tracker)
# ═══════════════════════════════════════════════════════════

def _translate(text: str | None) -> str | None:
    if not text or not _translator or len(text.strip()) == 0:
        return None
    try:
        return _translator.translate(text[:1000])
    except Exception:
        return None


def _parse_polygon_price(result: dict) -> dict:
    ts = result.get("t", 0) / 1000
    return {
        "date": date.fromtimestamp(ts),
        "open": result.get("o", 0),
        "high": result.get("h", 0),
        "low": result.get("l", 0),
        "close": result.get("c", 0),
        "volume": result.get("v", 0),
        "vwap": result.get("vw"),
    }


def _parse_polygon_news(item: dict) -> dict:
    pub = item.get("published_utc", "")
    try:
        published_at = datetime.fromisoformat(pub.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        published_at = datetime.utcnow()

    publisher = item.get("publisher", {})
    return {
        "title": item.get("title", ""),
        "url": item.get("article_url", ""),
        "source": publisher.get("name") if isinstance(publisher, dict) else None,
        "published_at": published_at,
        "summary": item.get("description"),
    }


async def sync_stock_data(ticker: str, days: int | None = None):
    """Fetch and store price, news, and analyst data for a single stock."""
    if days is None:
        days = 5

    to_date = date.today()
    from_date = to_date - timedelta(days=days)

    async with async_session() as session:
        stock = (await session.execute(
            select(Stock).where(Stock.ticker == ticker)
        )).scalar_one_or_none()
        if not stock:
            logger.warning(f"Stock {ticker} not found in database")
            return

        # --- Prices ---
        raw_prices = await polygon.get_daily_prices(
            ticker, from_date.isoformat(), to_date.isoformat()
        )
        for raw in raw_prices:
            p = _parse_polygon_price(raw)
            existing = (await session.execute(
                select(DailyPrice).where(
                    DailyPrice.stock_id == stock.id,
                    DailyPrice.trade_date == p["date"],
                )
            )).scalar_one_or_none()
            if existing:
                existing.open = p["open"]
                existing.high = p["high"]
                existing.low = p["low"]
                existing.close = p["close"]
                existing.volume = p["volume"]
                existing.vwap = p.get("vwap")
            else:
                session.add(DailyPrice(
                    stock_id=stock.id,
                    trade_date=p["date"],
                    open=p["open"],
                    high=p["high"],
                    low=p["low"],
                    close=p["close"],
                    volume=p["volume"],
                    vwap=p.get("vwap"),
                ))

        # --- News ---
        raw_news = await polygon.get_news(ticker, limit=10)
        for raw in raw_news:
            n = _parse_polygon_news(raw)
            existing = (await session.execute(
                select(News).where(News.url == n["url"])
            )).scalar_one_or_none()
            if not existing:
                title_cn = _translate(n["title"])
                summary_cn = _translate(n.get("summary"))
                session.add(News(
                    stock_id=stock.id,
                    title=n["title"],
                    url=n["url"],
                    source=n.get("source"),
                    published_at=n["published_at"],
                    summary=n.get("summary"),
                    title_cn=title_cn,
                    summary_cn=summary_cn,
                ))

        # --- Analyst ratings ---
        target = await finnhub.get_price_target(ticker)
        ratings = await finnhub.get_analyst_ratings(ticker)
        earnings = await finnhub.get_earnings_calendar(ticker)

        next_earnings_date = None
        if earnings and isinstance(earnings, dict):
            ec = earnings.get("earningsCalendar", [])
            if ec:
                try:
                    next_earnings_date = date.fromisoformat(ec[0].get("date", ""))
                except (ValueError, IndexError):
                    pass

        existing_rating = (await session.execute(
            select(AnalystRating).where(AnalystRating.ticker == ticker)
        )).scalar_one_or_none()

        rating_data = {
            "ticker": ticker,
            "target_high": target.get("targetHigh") if target else None,
            "target_low": target.get("targetLow") if target else None,
            "target_mean": target.get("targetMean") if target else None,
            "next_earnings": next_earnings_date,
        }

        if ratings and isinstance(ratings, list) and len(ratings) > 0:
            latest = ratings[0]
            rating_data.update({
                "strong_buy": latest.get("strongBuy", 0),
                "buy": latest.get("buy", 0),
                "hold": latest.get("hold", 0),
                "sell": latest.get("sell", 0),
                "strong_sell": latest.get("strongSell", 0),
            })

        metrics = await finnhub.get_basic_metrics(ticker)
        if metrics:
            rating_data["pe_ratio"] = metrics.get("peBasicExclExtraTTM")
            rating_data["ps_ratio"] = metrics.get("psTTM")
            rating_data["week52_high"] = metrics.get("52WeekHigh")
            rating_data["week52_low"] = metrics.get("52WeekLow")

        if existing_rating:
            for k, v in rating_data.items():
                if k != "ticker" and v is not None:
                    setattr(existing_rating, k, v)
        else:
            session.add(AnalystRating(**rating_data))

        # --- Insider transactions ---
        insiders = await finnhub.get_insider_transactions(ticker)
        for txn in insiders[:20]:
            source_id = txn.get("id", "")
            if not source_id:
                continue
            existing_txn = (await session.execute(
                select(InsiderTransaction).where(InsiderTransaction.source_id == source_id)
            )).scalar_one_or_none()
            if not existing_txn:
                filing = txn.get("filingDate", "")
                try:
                    filing_date = date.fromisoformat(filing) if filing else None
                except ValueError:
                    filing_date = None
                session.add(InsiderTransaction(
                    ticker=ticker,
                    name=txn.get("name", ""),
                    share=txn.get("share"),
                    change=txn.get("change"),
                    filing_date=filing_date,
                    transaction_code=txn.get("transactionCode"),
                    transaction_price=txn.get("transactionPrice"),
                    source_id=source_id,
                ))

        await session.commit()
        logger.info(f"Synced data for {ticker}")


async def sync_all_stocks(days: int | None = None):
    """Sync data for all tracked stocks."""
    async with async_session() as session:
        stocks = (await session.execute(select(Stock))).scalars().all()

    logger.info(f"Starting sync for {len(stocks)} stocks")
    for stock in stocks:
        try:
            await sync_stock_data(stock.ticker, days=days)
        except Exception as e:
            logger.error(f"Failed to sync {stock.ticker}: {e}")

    logger.info("Sync complete")


async def backfill_stock(ticker: str):
    """Initial data load for a newly added stock."""
    await sync_stock_data(ticker, days=BACKFILL_DAYS)


# ═══════════════════════════════════════════════════════════
# Scheduler Lifecycle
# ═══════════════════════════════════════════════════════════

def start_scheduler():
    """Start background scheduler with both jobs."""
    # Alert checking every 5 minutes
    scheduler.add_job(
        check_alerts, "interval", minutes=5,
        id="check_alerts", replace_existing=True,
    )
    # Daily data sync (Beijing time 6:00 AM = UTC 22:00 previous day)
    utc_hour = (DAILY_UPDATE_HOUR - 8) % 24  # Beijing -> UTC
    scheduler.add_job(
        sync_all_stocks, "cron", hour=utc_hour, minute=DAILY_UPDATE_MINUTE,
        id="daily_sync", replace_existing=True,
    )
    scheduler.start()
    logger.info("Scheduler started: alert check (5min) + daily sync (UTC %02d:%02d)", utc_hour, DAILY_UPDATE_MINUTE)


def stop_scheduler():
    """Stop the background scheduler."""
    if scheduler.running:
        scheduler.shutdown(wait=False)
