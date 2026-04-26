from __future__ import annotations

from fastapi import APIRouter, Request, Depends
from fastapi.templating import Jinja2Templates
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.models import Stock, DailyPrice
from app.services.analyzer import generate_summary

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")

_VOL_MAP = {"放量": "high", "缩量": "low", "平量": "normal"}


@router.get("/")
async def dashboard(request: Request, db: AsyncSession = Depends(get_db)):
    stocks = (await db.execute(select(Stock).order_by(Stock.added_at))).scalars().all()

    stock_cards = []
    for stock in stocks:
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
            })

    return templates.TemplateResponse("dashboard.html", {
        "request": request,
        "stocks": stock_cards,
    })
