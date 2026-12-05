from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import (
    STOCK_ENRICHMENT_TTL_SECONDS,
    STOCK_ENRICHMENT_YFINANCE_TIMEOUT_SECONDS,
)
from app.database import async_session
from app.models import StockEnrichment
from app.services import market
from app.services.beta import calc_beta
from app.services.fundamental_engine import _fetch_stock_data_sync, analyze_fundamentals
from app.services.fundamentals import _get_fundamentals_sync

logger = logging.getLogger(__name__)

_refresh_locks: dict[str, asyncio.Lock] = {}
_refreshing: set[str] = set()
_background_tasks: set[asyncio.Task] = set()


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def is_refreshing(ticker: str) -> bool:
    return ticker in _refreshing


def claim_refresh(ticker: str) -> bool:
    """Atomically claim a refresh within this worker."""
    ticker = ticker.upper()
    if ticker in _refreshing:
        return False
    _refreshing.add(ticker)
    return True


def schedule_refresh(ticker: str, force: bool = False) -> bool:
    ticker = ticker.upper()
    if not claim_refresh(ticker):
        return False

    task = asyncio.create_task(refresh_enrichment(ticker, force, claimed=True))
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)
    return True


async def cancel_refresh_tasks() -> None:
    tasks = list(_background_tasks)
    for task in tasks:
        task.cancel()
    if tasks:
        await asyncio.gather(*tasks, return_exceptions=True)
    _background_tasks.clear()


def _decode_row(row: StockEnrichment | None) -> dict[str, Any]:
    if row is None:
        return {
            "status": "missing",
            "payload": None,
            "refreshed_at": None,
            "age_seconds": None,
            "stale": True,
            "error": None,
        }

    try:
        payload = json.loads(row.payload or "{}")
    except (TypeError, ValueError):
        payload = None

    age = max((_utcnow() - row.refreshed_at).total_seconds(), 0)
    fresh = payload is not None and age <= STOCK_ENRICHMENT_TTL_SECONDS and not row.error
    return {
        "status": "ready" if fresh else "stale",
        "payload": payload,
        "refreshed_at": row.refreshed_at.isoformat(),
        "age_seconds": round(age, 1),
        "stale": not fresh,
        "error": row.error,
    }


async def load_enrichment(db: AsyncSession, ticker: str) -> dict[str, Any]:
    row = await db.get(StockEnrichment, ticker.upper())
    return _decode_row(row)


def _fetch_yfinance_bundle(ticker: str) -> dict[str, Any]:
    import yfinance as yf

    stock = yf.Ticker(ticker)
    fundamentals = _get_fundamentals_sync(ticker, stock=stock)
    stock_data = _fetch_stock_data_sync(ticker, stock=stock)
    if fundamentals is None and stock_data.get("error"):
        raise RuntimeError(stock_data["error"])
    return {
        "fundamentals": fundamentals,
        "fa": analyze_fundamentals(stock_data),
    }


async def _safe_result(awaitable, label: str) -> tuple[Any, str | None]:
    try:
        return await awaitable, None
    except Exception as exc:
        logger.warning("%s enrichment failed for %s: %s", label, type(exc).__name__, exc)
        return None, f"{label}: {type(exc).__name__}: {exc}"


async def refresh_enrichment(
    ticker: str,
    force: bool = False,
    claimed: bool = False,
) -> dict[str, Any]:
    """Refresh cached stock data once at a time, outside the page request path."""
    ticker = ticker.upper()
    lock = _refresh_locks.setdefault(ticker, asyncio.Lock())

    if not claimed and not claim_refresh(ticker):
        async with async_session() as session:
            return await load_enrichment(session, ticker)

    async with lock:
        async with async_session() as session:
            cached = await load_enrichment(session, ticker)
        if not force and not cached["stale"]:
            return cached

        try:
            yf_task = asyncio.create_task(
                asyncio.wait_for(
                    asyncio.to_thread(_fetch_yfinance_bundle, ticker),
                    timeout=STOCK_ENRICHMENT_YFINANCE_TIMEOUT_SECONDS,
                )
            )
            quote_task = asyncio.create_task(
                asyncio.wait_for(market.fetch_quote(ticker), timeout=12)
            )
            beta_task = asyncio.create_task(asyncio.wait_for(calc_beta(ticker), timeout=20))

            (yf_result, yf_error), (quote, quote_error), (beta, beta_error) = await asyncio.gather(
                _safe_result(yf_task, "yfinance"),
                _safe_result(quote_task, "quote"),
                _safe_result(beta_task, "beta"),
            )

            new_values = {
                "fundamentals": (yf_result or {}).get("fundamentals"),
                "fa": (yf_result or {}).get("fa"),
                "quote": quote,
                "beta": beta,
            }
            payload = dict(cached.get("payload") or {})
            for key, value in new_values.items():
                if value is not None:
                    payload[key] = value
            payload["last_attempt_at"] = _utcnow().isoformat()
            payload["warnings"] = {
                "yfinance": yf_error,
                "quote": quote_error,
                "beta": beta_error,
            }

            async with async_session() as session:
                row = await session.get(StockEnrichment, ticker)
                if row is None:
                    row = StockEnrichment(ticker=ticker)
                    session.add(row)
                row.payload = json.dumps(payload, ensure_ascii=False, default=str)
                row.refreshed_at = _utcnow()
                row.error = yf_error
                await session.commit()

            return {
                "status": "ready" if not yf_error else "partial",
                "payload": payload,
                "refreshed_at": row.refreshed_at.isoformat(),
                "age_seconds": 0,
                "stale": bool(yf_error),
                "error": row.error,
            }
        finally:
            _refreshing.discard(ticker)
