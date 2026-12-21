from __future__ import annotations

import asyncio
import json
import re
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import AnalystRating, Stock, StockPrincipleReview
from app.services.principles import (
    CHECK_ITEMS,
    FETCH_CONCURRENCY,
    MAX_TRACKED_FETCH,
    PRINCIPLES,
    STATUS_VALUES,
    empty_review,
    evaluate_fundamentals,
    fetch_yahoo_metrics,
    merge_metrics,
    metrics_from_enrichment,
    metrics_from_ratings,
    needs_live_metrics,
)
from app.services.stock_enrichment import load_enrichment
from app.templating import templates

router = APIRouter()
TICKER_RE = re.compile(r"^[A-Z0-9.\-]{1,10}$")
NOTE_LIMIT = 2000


class PrincipleReviewIn(BaseModel):
    why_hold: str = Field(default="", max_length=NOTE_LIMIT)
    story_changed: bool = False
    story_note: str = Field(default="", max_length=NOTE_LIMIT)
    status_before: str = "watch"
    status_search: str = "watch"
    status_fundamentals: str = "watch"
    status_avoid: str = "watch"
    status_hold: str = "watch"
    checks: dict[str, bool] = Field(default_factory=dict)


def _normalize_ticker(ticker: str) -> str:
    value = (ticker or "").strip().upper()
    if not TICKER_RE.match(value):
        raise HTTPException(status_code=400, detail="Invalid ticker")
    return value


def _status(value: str) -> str:
    return value if value in STATUS_VALUES else "watch"


def _review_to_dict(row: StockPrincipleReview | None, ticker: str) -> dict[str, Any]:
    if row is None:
        return empty_review(ticker)
    try:
        checks = json.loads(row.checks_json or "{}")
    except (TypeError, ValueError):
        checks = {}
    merged = {item["id"]: bool(checks.get(item["id"])) for item in CHECK_ITEMS}
    return {
        "ticker": row.ticker,
        "why_hold": row.why_hold or "",
        "story_changed": bool(row.story_changed),
        "story_note": row.story_note or "",
        "status_before": row.status_before or "watch",
        "status_search": row.status_search or "watch",
        "status_fundamentals": row.status_fundamentals or "watch",
        "status_avoid": row.status_avoid or "watch",
        "status_hold": row.status_hold or "watch",
        "checks": merged,
        "updated_at": row.updated_at.strftime("%Y-%m-%d %H:%M") if row.updated_at else None,
    }


def _ratings_dict(row: AnalystRating | None) -> dict[str, Any]:
    if row is None:
        return {}
    return {
        "pe_ratio": row.pe_ratio,
        "ps_ratio": row.ps_ratio,
        "week52_high": row.week52_high,
        "week52_low": row.week52_low,
    }


async def load_cached_metrics(db: AsyncSession, ticker: str) -> dict[str, Any]:
    cached = await load_enrichment(db, ticker)
    ratings = (
        await db.execute(select(AnalystRating).where(AnalystRating.ticker == ticker))
    ).scalar_one_or_none()
    return merge_metrics(
        metrics_from_enrichment(cached.get("payload") or {}),
        metrics_from_ratings(_ratings_dict(ratings)),
    )


async def resolve_metrics(db: AsyncSession, ticker: str) -> dict[str, Any]:
    metrics = await load_cached_metrics(db, ticker)
    if needs_live_metrics(metrics):
        live = await fetch_yahoo_metrics(ticker)
        metrics = merge_metrics(live, metrics)
    return metrics


async def build_stock_principle_view(
    db: AsyncSession,
    stock: Stock,
    metrics: dict[str, Any] | None = None,
) -> dict[str, Any]:
    review_row = await db.get(StockPrincipleReview, stock.ticker)
    if metrics is None:
        metrics = await resolve_metrics(db, stock.ticker)
    return {
        "ticker": stock.ticker,
        "name": stock.name,
        "review": _review_to_dict(review_row, stock.ticker),
        "auto": evaluate_fundamentals(metrics),
    }


@router.get("/principles")
async def principles_page(request: Request, db: AsyncSession = Depends(get_db)):
    stocks = (await db.execute(select(Stock).order_by(Stock.added_at))).scalars().all()
    visible = list(stocks[:MAX_TRACKED_FETCH])
    cached_metrics = []
    for stock in visible:
        cached_metrics.append(await load_cached_metrics(db, stock.ticker))

    semaphore = asyncio.Semaphore(FETCH_CONCURRENCY)

    async def fill_live(ticker: str, metrics: dict[str, Any]) -> dict[str, Any]:
        if not needs_live_metrics(metrics):
            return metrics
        async with semaphore:
            live = await fetch_yahoo_metrics(ticker)
        return merge_metrics(live, metrics)

    filled = await asyncio.gather(
        *(fill_live(stock.ticker, metrics) for stock, metrics in zip(visible, cached_metrics))
    ) if visible else []

    views = []
    for stock, metrics in zip(visible, filled):
        views.append(await build_stock_principle_view(db, stock, metrics))

    skipped = max(len(stocks) - len(visible), 0)
    return templates.TemplateResponse("principles.html", {
        "request": request,
        "principles": PRINCIPLES,
        "check_items": CHECK_ITEMS,
        "stocks": views,
        "skipped": skipped,
    })


@router.get("/api/principles/{ticker}")
async def get_principle_review(ticker: str, db: AsyncSession = Depends(get_db)):
    ticker = _normalize_ticker(ticker)
    stock = (await db.execute(select(Stock).where(Stock.ticker == ticker))).scalar_one_or_none()
    if not stock:
        raise HTTPException(status_code=404, detail="Stock not found")
    return await build_stock_principle_view(db, stock)


@router.post("/api/principles/{ticker}")
async def save_principle_review(
    ticker: str,
    data: PrincipleReviewIn,
    db: AsyncSession = Depends(get_db),
):
    ticker = _normalize_ticker(ticker)
    stock = (await db.execute(select(Stock).where(Stock.ticker == ticker))).scalar_one_or_none()
    if not stock:
        raise HTTPException(status_code=404, detail="Stock not found")

    allowed = {item["id"] for item in CHECK_ITEMS}
    checks = {key: bool(value) for key, value in data.checks.items() if key in allowed}

    row = await db.get(StockPrincipleReview, ticker)
    if row is None:
        row = StockPrincipleReview(ticker=ticker)
        db.add(row)
    row.why_hold = data.why_hold.strip()
    row.story_changed = bool(data.story_changed)
    row.story_note = data.story_note.strip()
    row.status_before = _status(data.status_before)
    row.status_search = _status(data.status_search)
    row.status_fundamentals = _status(data.status_fundamentals)
    row.status_avoid = _status(data.status_avoid)
    row.status_hold = _status(data.status_hold)
    row.checks_json = json.dumps(checks, ensure_ascii=False)
    row.updated_at = datetime.utcnow()
    await db.commit()
    await db.refresh(row)
    return _review_to_dict(row, ticker)
