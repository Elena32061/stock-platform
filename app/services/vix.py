from __future__ import annotations

import csv
import io
import time
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

VIX_CSV_URL = "https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv"
VIX_CACHE_TTL = 3600

_cache: tuple[float, list[dict[str, Any]]] | None = None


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
        "provider": "cboe",
        "source": source,
        "cache_age_seconds": age,
        "error": error,
        "error_type": error_type,
    }


def _range_to_cutoff(range_: str) -> datetime | None:
    today = datetime.now(timezone.utc)
    normalized = (range_ or "1y").strip().lower()
    mapping = {
        "1d": 7,
        "5d": 14,
        "1mo": 45,
        "3mo": 120,
        "6mo": 240,
        "1y": 400,
        "2y": 800,
        "5y": 2000,
        "10y": 4000,
    }

    if normalized == "max":
        return None
    if normalized == "ytd":
        return datetime(today.year, 1, 1, tzinfo=timezone.utc) - timedelta(days=7)

    days = mapping.get(normalized)
    if days is None:
        raise ValueError(f"Unsupported VIX range: {range_}")
    return today - timedelta(days=days)


async def _load_rows() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    global _cache

    now = time.time()
    if _cache and now - _cache[0] < VIX_CACHE_TTL:
        return _cache[1], _build_meta(source="fresh_cache", fetched_at=_cache[0])

    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.get(VIX_CSV_URL, headers={"User-Agent": "Mozilla/5.0"})
        resp.raise_for_status()
        content = resp.text

    rows: list[dict[str, Any]] = []
    reader = csv.DictReader(io.StringIO(content))
    for row in reader:
        dt = datetime.strptime(row["DATE"], "%m/%d/%Y").replace(tzinfo=timezone.utc)
        rows.append(
            {
                "date": dt,
                "open": float(row["OPEN"]),
                "high": float(row["HIGH"]),
                "low": float(row["LOW"]),
                "close": float(row["CLOSE"]),
            }
        )

    rows.sort(key=lambda item: item["date"])
    _cache = (now, rows)
    return rows, _build_meta(source="network", fetched_at=now)


def _rows_to_chart(rows: list[dict[str, Any]]) -> dict[str, Any]:
    if not rows:
        return {"chart": {"result": [], "error": None}}

    timestamps = [int(item["date"].timestamp()) for item in rows]
    opens = [item["open"] for item in rows]
    highs = [item["high"] for item in rows]
    lows = [item["low"] for item in rows]
    closes = [item["close"] for item in rows]
    volumes = [0 for _ in rows]
    previous_close = closes[-2] if len(closes) > 1 else None

    return {
        "chart": {
            "result": [
                {
                    "meta": {
                        "symbol": "^VIX",
                        "currency": "USD",
                        "exchangeName": "CBOE Index",
                        "regularMarketPrice": closes[-1],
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


async def fetch_chart(
    ticker: str,
    range_: str = "1y",
    interval: str = "1d",
    include_meta: bool = False,
) -> dict | tuple[dict, dict[str, Any]]:
    if ticker.upper() != "^VIX":
        raise ValueError(f"Unsupported VIX ticker: {ticker}")
    if interval != "1d":
        raise ValueError(f"Unsupported VIX interval: {interval}")

    rows, meta = await _load_rows()
    cutoff = _range_to_cutoff(range_)
    if cutoff is not None:
        rows = [item for item in rows if item["date"] >= cutoff]

    data = _rows_to_chart(rows)
    return (data, meta) if include_meta else data


async def fetch_quote(
    ticker: str,
    include_meta: bool = False,
) -> dict | None | tuple[dict | None, dict[str, Any]]:
    if ticker.upper() != "^VIX":
        raise ValueError(f"Unsupported VIX ticker: {ticker}")

    data, meta = await fetch_chart("^VIX", range_="5d", interval="1d", include_meta=True)
    result = data.get("chart", {}).get("result", [])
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
    if price is not None and prev_close not in (None, 0):
        change_pct = round((price / prev_close - 1) * 100, 2)

    quote = {
        "ticker": "^VIX",
        "price": price,
        "previousClose": prev_close,
        "changePct": change_pct,
        "currency": quote_meta.get("currency"),
        "exchangeName": quote_meta.get("exchangeName"),
    }
    return (quote, meta) if include_meta else quote
