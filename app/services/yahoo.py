from __future__ import annotations
import asyncio
import logging
import time
from datetime import date, datetime, timezone
from typing import Any
from urllib.parse import quote

from app.config import YAHOO_CACHE_TTL
from app.services.http import get_http_client

logger = logging.getLogger(__name__)
_cache: dict[str, tuple[float, dict[str, Any]]] = {}


def _build_meta(
    *,
    source: str,
    fetched_at: float | None = None,
    error: str | None = None,
    error_type: str | None = None,
) -> dict[str, Any]:
    age = None
    if fetched_at is not None:
        age = round(max(time.time() - fetched_at, 0), 1)
    return {
        "provider": "yahoo",
        "source": source,
        "cache_age_seconds": age,
        "error": error,
        "error_type": error_type,
    }


async def fetch_chart(
    ticker: str,
    range_: str = "1y",
    interval: str = "1d",
    include_meta: bool = False,
) -> dict | tuple[dict, dict[str, Any]]:
    """Fetch chart data from Yahoo Finance with in-memory caching."""
    cache_key = f"{ticker}:{range_}:{interval}"
    now = time.time()

    cached = _cache.get(cache_key)
    if cached and now - cached[0] < YAHOO_CACHE_TTL:
        data = cached[1]
        meta = _build_meta(source="fresh_cache", fetched_at=cached[0])
        return (data, meta) if include_meta else data

    url = (
        f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(ticker, safe='')}"
        f"?range={range_}&interval={interval}&includePrePost=false&events=div%2Csplit"
    )

    try:
        resp = await get_http_client().get(url)
        resp.raise_for_status()
        data = resp.json()
    except Exception as exc:
        if cached:
            fetched_at, data = cached
            meta = _build_meta(
                source="stale_cache",
                fetched_at=fetched_at,
                error=str(exc),
                error_type=type(exc).__name__,
            )
            logger.warning(
                "Yahoo fetch failed for %s; using stale cache aged %.1fs (%s: %s)",
                cache_key,
                now - fetched_at,
                type(exc).__name__,
                exc,
            )
            return (data, meta) if include_meta else data

        logger.warning(
            "Yahoo fetch failed for %s with no cache available (%s: %s)",
            cache_key,
            type(exc).__name__,
            exc,
        )
        raise

    _cache[cache_key] = (now, data)
    meta = _build_meta(source="network", fetched_at=now)
    return (data, meta) if include_meta else data


async def fetch_quote(
    ticker: str,
    include_meta: bool = False,
) -> dict | None | tuple[dict | None, dict[str, Any]]:
    """Extract a quick quote (price + change) from chart data."""
    data, chart_meta = await fetch_chart(
        ticker,
        range_="5d",
        interval="1d",
        include_meta=True,
    )
    result = data.get("chart", {}).get("result", [])
    if not result:
        chart_meta = {
            **chart_meta,
            "error": chart_meta.get("error") or "No chart result",
            "error_type": chart_meta.get("error_type") or "EmptyResult",
        }
        return (None, chart_meta) if include_meta else None

    quote_meta = result[0].get("meta", {})
    price = quote_meta.get("regularMarketPrice")
    prev_close = quote_meta.get("previousClose", quote_meta.get("chartPreviousClose"))

    change_pct = None
    if price and prev_close and prev_close != 0:
        change_pct = round((price / prev_close - 1) * 100, 2)

    quote = {
        "ticker": ticker,
        "price": price,
        "previousClose": prev_close,
        "changePct": change_pct,
        "currency": quote_meta.get("currency"),
        "exchangeName": quote_meta.get("exchangeName"),
    }
    return (quote, chart_meta) if include_meta else quote


def range_for_days(days: int) -> str:
    if days <= 7:
        return "5d"
    if days <= 35:
        return "1mo"
    if days <= 100:
        return "3mo"
    if days <= 200:
        return "6mo"
    if days <= 400:
        return "1y"
    if days <= 800:
        return "2y"
    return "5y"


def parse_daily_bars(chart: dict[str, Any]) -> list[dict[str, Any]]:
    result = chart.get("chart", {}).get("result") or []
    if not result:
        return []

    node = result[0]
    timestamps = node.get("timestamp") or []
    quote_block = ((node.get("indicators") or {}).get("quote") or [{}])[0]
    opens = quote_block.get("open") or []
    highs = quote_block.get("high") or []
    lows = quote_block.get("low") or []
    closes = quote_block.get("close") or []
    volumes = quote_block.get("volume") or []

    bars: list[dict[str, Any]] = []
    for i, ts in enumerate(timestamps):
        close = closes[i] if i < len(closes) else None
        if close is None:
            continue
        bars.append({
            "date": datetime.fromtimestamp(int(ts), tz=timezone.utc).date(),
            "open": float(opens[i]) if i < len(opens) and opens[i] is not None else float(close),
            "high": float(highs[i]) if i < len(highs) and highs[i] is not None else float(close),
            "low": float(lows[i]) if i < len(lows) and lows[i] is not None else float(close),
            "close": float(close),
            "volume": int(volumes[i]) if i < len(volumes) and volumes[i] is not None else 0,
            "vwap": None,
        })
    return bars


async def fetch_daily_bars(ticker: str, days: int = 5) -> list[dict[str, Any]]:
    chart = await fetch_chart(ticker, range_=range_for_days(days), interval="1d")
    bars = parse_daily_bars(chart if isinstance(chart, dict) else {})
    if days > 0 and len(bars) > days:
        return bars[-days:]
    return bars


def _normalize_news_item(item: dict[str, Any]) -> dict[str, Any] | None:
    content = item.get("content") if isinstance(item.get("content"), dict) else item
    title = content.get("title") or item.get("title")
    url = (
        (content.get("canonicalUrl") or {}).get("url")
        if isinstance(content.get("canonicalUrl"), dict)
        else None
    ) or content.get("link") or item.get("link") or item.get("url")
    if not title or not url:
        return None

    published_raw = content.get("pubDate") or item.get("providerPublishTime")
    published_at = datetime.utcnow()
    if isinstance(published_raw, (int, float)):
        published_at = datetime.utcfromtimestamp(published_raw)
    elif isinstance(published_raw, str):
        try:
            published_at = datetime.fromisoformat(published_raw.replace("Z", "+00:00")).replace(tzinfo=None)
        except ValueError:
            pass

    provider = content.get("provider") if isinstance(content.get("provider"), dict) else {}
    source = provider.get("displayName") or item.get("publisher") or content.get("publisher")
    summary = content.get("summary") or item.get("summary")
    return {
        "title": title,
        "url": url,
        "source": source,
        "published_at": published_at,
        "summary": summary,
    }


def _fetch_company_bundle_sync(ticker: str) -> dict[str, Any]:
    import yfinance as yf

    stock = yf.Ticker(ticker)
    try:
        info = stock.info or {}
    except Exception:
        info = {}

    news_items: list[dict[str, Any]] = []
    try:
        for raw in (stock.news or [])[:10]:
            if isinstance(raw, dict):
                parsed = _normalize_news_item(raw)
                if parsed:
                    news_items.append(parsed)
    except Exception:
        news_items = []

    targets = {}
    try:
        targets = stock.analyst_price_targets or {}
    except Exception:
        targets = {}

    recs = {"strong_buy": 0, "buy": 0, "hold": 0, "sell": 0, "strong_sell": 0}
    try:
        recommendations = stock.recommendations
        if recommendations is not None and not recommendations.empty:
            latest = recommendations.iloc[0]
            recs = {
                "strong_buy": int(latest.get("strongBuy", 0) or 0),
                "buy": int(latest.get("buy", 0) or 0),
                "hold": int(latest.get("hold", 0) or 0),
                "sell": int(latest.get("sell", 0) or 0),
                "strong_sell": int(latest.get("strongSell", 0) or 0),
            }
    except Exception:
        pass

    next_earnings = None
    try:
        calendar = stock.calendar
        earnings_dates = None
        if isinstance(calendar, dict):
            earnings_dates = calendar.get("Earnings Date") or calendar.get("earningsDate")
        if earnings_dates:
            first = earnings_dates[0] if isinstance(earnings_dates, (list, tuple)) else earnings_dates
            if hasattr(first, "date"):
                next_earnings = first.date() if hasattr(first, "hour") else first
            elif isinstance(first, date):
                next_earnings = first
    except Exception:
        next_earnings = None

    insiders: list[dict[str, Any]] = []
    try:
        frame = stock.insider_transactions
        if frame is not None and not frame.empty:
            for idx, row in frame.head(20).iterrows():
                name = str(row.get("Insider") or row.get("insider") or "")
                filing = row.get("Start Date") or row.get("startDate")
                filing_date = None
                if hasattr(filing, "date"):
                    filing_date = filing.date()
                elif isinstance(filing, date):
                    filing_date = filing
                source_id = f"{ticker}:{name}:{filing_date}:{idx}"
                insiders.append({
                    "name": name or "Unknown",
                    "share": int(row["Shares"]) if row.get("Shares") == row.get("Shares") and row.get("Shares") is not None else None,
                    "change": None,
                    "filing_date": filing_date,
                    "transaction_code": str(row.get("Transaction") or "")[:10] or None,
                    "transaction_price": float(row["Value"]) if row.get("Value") == row.get("Value") and row.get("Value") is not None else None,
                    "source_id": source_id[:100],
                })
    except Exception:
        insiders = []

    return {
        "name": info.get("longName") or info.get("shortName") or ticker,
        "sector": info.get("sector"),
        "news": news_items,
        "target_high": targets.get("high") if isinstance(targets, dict) else None,
        "target_low": targets.get("low") if isinstance(targets, dict) else None,
        "target_mean": targets.get("mean") if isinstance(targets, dict) else None,
        "next_earnings": next_earnings,
        "pe_ratio": info.get("trailingPE"),
        "ps_ratio": info.get("priceToSalesTrailing12Months"),
        "week52_high": info.get("fiftyTwoWeekHigh"),
        "week52_low": info.get("fiftyTwoWeekLow"),
        "recommendations": recs,
        "insiders": insiders,
    }


async def fetch_company_bundle(ticker: str) -> dict[str, Any]:
    try:
        return await asyncio.to_thread(_fetch_company_bundle_sync, ticker)
    except Exception as exc:
        logger.warning("Yahoo company bundle failed for %s (%s: %s)", ticker, type(exc).__name__, exc)
        return {
            "name": ticker,
            "sector": None,
            "news": [],
            "recommendations": {},
            "insiders": [],
        }
