from __future__ import annotations
import logging
import time
from typing import Any

import httpx
from app.config import YAHOO_CACHE_TTL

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
        f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}"
        f"?range={range_}&interval={interval}&includePrePost=false&events=div%2Csplit"
    )

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(url, headers={"User-Agent": "Mozilla/5.0"})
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
