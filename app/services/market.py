from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import quote

import httpx

from app import config
from app.services import vix, yahoo

_cache: dict[str, tuple[float, dict[str, Any]]] = {}


def _build_meta(
    *,
    provider: str,
    source: str,
    fetched_at: float | None = None,
    error: str | None = None,
    error_type: str | None = None,
) -> dict[str, Any]:
    age = None
    if fetched_at is not None:
        age = round(max(time.time() - fetched_at, 0), 1)
    return {
        "provider": provider,
        "source": source,
        "cache_age_seconds": age,
        "error": error,
        "error_type": error_type,
    }


def _candidate_base_urls() -> list[str]:
    configured = (config.POLYGON_BASE_URL or "").strip().rstrip("/")
    if not configured:
        configured = "https://api.massive.com"

    candidates = [configured]
    alternate = {
        "https://api.massive.com": "https://api.polygon.io",
        "https://api.polygon.io": "https://api.massive.com",
    }.get(configured)
    if alternate:
        candidates.append(alternate)
    return candidates


def _range_to_dates(range_: str) -> tuple[str, str]:
    today = datetime.now(timezone.utc).date()
    normalized = (range_ or "1y").strip().lower()

    if normalized == "ytd":
        start = today.replace(month=1, day=1) - timedelta(days=7)
    else:
        lookup = {
            "1d": 7,
            "5d": 14,
            "1mo": 45,
            "3mo": 120,
            "6mo": 240,
            "1y": 400,
            "2y": 800,
            "5y": 2000,
            "10y": 4000,
            "max": 6000,
        }
        days = lookup.get(normalized)
        if days is None:
            raise ValueError(f"Unsupported Polygon range: {range_}")
        start = today - timedelta(days=days)

    return start.isoformat(), today.isoformat()


def _interval_to_multiplier(interval: str) -> tuple[int, str]:
    normalized = (interval or "1d").strip().lower()
    mapping = {
        "1d": (1, "day"),
        "1wk": (1, "week"),
        "1mo": (1, "month"),
    }
    if normalized not in mapping:
        raise ValueError(f"Unsupported Polygon interval: {interval}")
    return mapping[normalized]


async def _polygon_get_json(path: str, params: dict[str, str]) -> dict[str, Any]:
    if not config.POLYGON_API_KEY:
        raise RuntimeError("POLYGON_API_KEY is not configured")

    last_error: Exception | None = None
    query = {**params, "apiKey": config.POLYGON_API_KEY}

    for base_url in _candidate_base_urls():
        url = f"{base_url}{path}"
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.get(url, params=query, headers={"User-Agent": "Mozilla/5.0"})
                resp.raise_for_status()
                data = resp.json()
                if data.get("status") == "ERROR":
                    message = data.get("error") or data.get("message") or "Polygon returned an error"
                    raise RuntimeError(message)
                return data
        except Exception as exc:
            last_error = exc

    if last_error is None:
        raise RuntimeError("Polygon request failed before sending")
    raise last_error


def _to_yahoo_chart(ticker: str, polygon_data: dict[str, Any]) -> dict[str, Any]:
    results = polygon_data.get("results") or []
    if not results:
        return {"chart": {"result": [], "error": None}}

    timestamps: list[int] = []
    opens: list[float | None] = []
    highs: list[float | None] = []
    lows: list[float | None] = []
    closes: list[float | None] = []
    volumes: list[int | None] = []

    for bar in results:
        timestamps.append(int((bar.get("t") or 0) / 1000))
        opens.append(bar.get("o"))
        highs.append(bar.get("h"))
        lows.append(bar.get("l"))
        closes.append(bar.get("c"))
        volumes.append(bar.get("v"))

    previous_close = next((value for value in reversed(closes[:-1]) if value is not None), None)
    last_close = next((value for value in reversed(closes) if value is not None), None)

    return {
        "chart": {
            "result": [
                {
                    "meta": {
                        "symbol": ticker.upper(),
                        "currency": "USD",
                        "exchangeName": "Polygon Stocks",
                        "regularMarketPrice": last_close,
                        "previousClose": previous_close,
                        "chartPreviousClose": previous_close,
                    },
                    "timestamp": timestamps,
                    "indicators": {
                        "quote": [
                            {
                                "open": opens,
                                "high": highs,
                                "low": lows,
                                "close": closes,
                                "volume": volumes,
                            }
                        ],
                        "adjclose": [{"adjclose": closes}],
                    },
                }
            ],
            "error": None,
        }
    }


async def _fetch_polygon_chart(
    ticker: str,
    range_: str = "1y",
    interval: str = "1d",
    include_meta: bool = False,
) -> dict | tuple[dict, dict[str, Any]]:
    cache_key = f"polygon:{ticker}:{range_}:{interval}"
    now = time.time()

    cached = _cache.get(cache_key)
    if cached and now - cached[0] < config.POLYGON_CACHE_TTL:
        meta = _build_meta(provider="polygon", source="fresh_cache", fetched_at=cached[0])
        return (cached[1], meta) if include_meta else cached[1]

    start, end = _range_to_dates(range_)
    multiplier, timespan = _interval_to_multiplier(interval)
    path = f"/v2/aggs/ticker/{quote(ticker.upper(), safe='')}/range/{multiplier}/{timespan}/{start}/{end}"
    raw = await _polygon_get_json(
        path,
        {"adjusted": "true", "sort": "asc", "limit": "5000"},
    )
    data = _to_yahoo_chart(ticker, raw)
    _cache[cache_key] = (now, data)
    meta = _build_meta(provider="polygon", source="network", fetched_at=now)
    return (data, meta) if include_meta else data


async def fetch_chart(
    ticker: str,
    range_: str = "1y",
    interval: str = "1d",
    include_meta: bool = False,
) -> dict | tuple[dict, dict[str, Any]]:
    if ticker.upper() == "^VIX":
        return await vix.fetch_chart(ticker, range_=range_, interval=interval, include_meta=include_meta)

    errors: list[str] = []

    try:
        return await _fetch_polygon_chart(ticker, range_=range_, interval=interval, include_meta=include_meta)
    except Exception as exc:
        errors.append(f"polygon: {exc}")

    try:
        data = await yahoo.fetch_chart(ticker, range_=range_, interval=interval, include_meta=include_meta)
        if include_meta and isinstance(data, tuple):
            chart, meta = data
            meta = {**meta, "error": "; ".join(errors) if errors else meta.get("error")}
            return chart, meta
        return data
    except Exception as exc:
        errors.append(f"yahoo: {exc}")

    raise RuntimeError("; ".join(errors))


async def fetch_quote(
    ticker: str,
    include_meta: bool = False,
) -> dict | None | tuple[dict | None, dict[str, Any]]:
    data = await fetch_chart(ticker, range_="5d", interval="1d", include_meta=True)
    chart, meta = data if isinstance(data, tuple) else (data, _build_meta(provider="unknown", source="network"))

    result = chart.get("chart", {}).get("result", [])
    if not result:
        meta = {
            **meta,
            "error": meta.get("error") or "No chart result",
            "error_type": meta.get("error_type") or "EmptyResult",
        }
        return (None, meta) if include_meta else None

    quote_meta = result[0].get("meta", {})
    price = quote_meta.get("regularMarketPrice")
    prev_close = quote_meta.get("previousClose", quote_meta.get("chartPreviousClose"))

    change_pct = None
    if price and prev_close and prev_close != 0:
        change_pct = round((price / prev_close - 1) * 100, 2)

    quote_data = {
        "ticker": ticker.upper(),
        "price": price,
        "previousClose": prev_close,
        "changePct": change_pct,
        "currency": quote_meta.get("currency"),
        "exchangeName": quote_meta.get("exchangeName"),
    }
    return (quote_data, meta) if include_meta else quote_data
