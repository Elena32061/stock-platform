from __future__ import annotations

from fastapi import APIRouter, Request, Depends
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.models import Stock, DailyPrice, StockPrincipleReview
from app.services.analyzer import generate_summary
from app.templating import templates

router = APIRouter()

_VOL_MAP = {"放量": "high", "缩量": "low", "平量": "normal"}


@router.get("/")
async def dashboard(request: Request, db: AsyncSession = Depends(get_db)):
    stocks = (await db.execute(select(Stock).order_by(Stock.added_at))).scalars().all()
    reviews = {
        row.ticker: row
        for row in (await db.execute(select(StockPrincipleReview))).scalars().all()
    }

    stock_cards = []
    for stock in stocks:
        review = reviews.get(stock.ticker)
        # Get historical prices from DB for streak/volume analysis
        prices = (await db.execute(
            select(DailyPrice)
            .where(DailyPrice.stock_id == stock.id)
            .order_by(desc(DailyPrice.trade_date))
            .limit(60)
        )).scalars().all()

        price_dicts = sorted(
            [{"trade_date": p.trade_date.isoformat(), "open": p.open, "high": p.high,
              "low": p.low, "close": p.close, "volume": p.volume} for p in prices],
            key=lambda x: x["trade_date"],
        )

        if price_dicts:
            summary = generate_summary(price_dicts, stock.ticker)
            stock_cards.append({
                "ticker": stock.ticker,
                "name": stock.name,
                "tag": stock.tag,
                "current_price": summary["current_price"],
                "daily_change": summary["daily_change"],
                "weekly_change": summary["weekly_change"],
                "streak_direction": summary["streak"]["direction"],
                "streak_days": summary["streak"]["days"],
                "volume_trend": _VOL_MAP.get(summary["volume_trend"], "normal"),
                "why_hold": (review.why_hold if review else "") or "",
                "story_changed": bool(review.story_changed) if review else False,
            })
        else:
            stock_cards.append({
                "ticker": stock.ticker,
                "name": stock.name,
                "tag": stock.tag,
                "current_price": 0,
                "daily_change": 0,
                "weekly_change": 0,
                "streak_direction": "flat",
                "streak_days": 0,
                "volume_trend": "normal",
                "why_hold": (review.why_hold if review else "") or "",
                "story_changed": bool(review.story_changed) if review else False,
            })

    return templates.TemplateResponse("dashboard.html", {
        "request": request,
        "stocks": stock_cards,
    })
