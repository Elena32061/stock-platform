from fastapi import APIRouter, Request, Depends, Form, HTTPException
from fastapi.responses import RedirectResponse
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.models import Stock, DailyPrice, News, AnalystRating, InsiderTransaction, StockPrincipleReview
from app.routers.principles import build_stock_principle_view
from app.services.principles import CHECK_ITEMS, PRINCIPLES
from app.services.analyzer import generate_summary, _build_comment
from app.services.scheduler import backfill_stock, sync_stock_data
from app.services.yahoo import fetch_company_bundle
from app.services.fundamentals import format_number
from app.services.money_flow import analyze_money_flow
from app.services.technical import analyze_technicals
from app.services.stock_enrichment import (
    is_refreshing,
    load_enrichment,
    schedule_refresh,
)
from app.templating import templates

router = APIRouter()

PERIOD_DAYS = {"1w": 7, "1m": 30, "3m": 90}

# Map Chinese volume trend for template
_VOL_MAP = {"放量": "high", "缩量": "low", "平量": "normal"}


@router.get("/stock/{ticker}")
async def stock_detail(
    request: Request,
    ticker: str,
    period: str = "1m",
    db: AsyncSession = Depends(get_db),
):
    stock = (await db.execute(
        select(Stock).where(Stock.ticker == ticker.upper())
    )).scalar_one_or_none()
    if not stock:
        raise HTTPException(status_code=404, detail="Stock not found")

    days = PERIOD_DAYS.get(period, 30)

    prices = (await db.execute(
        select(DailyPrice)
        .where(DailyPrice.stock_id == stock.id)
        .order_by(desc(DailyPrice.trade_date))
        .limit(days + 60)
    )).scalars().all()

    price_dicts = sorted(
        [{"trade_date": p.trade_date.isoformat(), "open": p.open, "high": p.high,
          "low": p.low, "close": p.close, "volume": p.volume} for p in prices],
        key=lambda x: x["trade_date"],
    )

    summary = generate_summary(price_dicts, stock.ticker) if price_dicts else {}

    enrichment = await load_enrichment(db, stock.ticker)
    cached = enrichment.get("payload") or {}
    quote = cached.get("quote")
    if quote and quote.get("price") and summary:
        summary["current_price"] = quote["price"]
        if quote.get("changePct") is not None:
            summary["daily_change"] = quote["changePct"]
        summary["comment"] = _build_comment(summary)

    # Map volume_trend for template
    if summary and "volume_trend" in summary:
        summary["volume_trend"] = _VOL_MAP.get(summary["volume_trend"], "normal")

    # Format streak for display
    if summary and "streak" in summary:
        streak = summary["streak"]
        if streak["direction"] == "up" and streak["days"] >= 2:
            summary["streak"] = f"连涨 {streak['days']} 天"
        elif streak["direction"] == "down" and streak["days"] >= 2:
            summary["streak"] = f"连跌 {streak['days']} 天"
        else:
            summary["streak"] = None

    display_prices = price_dicts[-days:] if len(price_dicts) > days else price_dicts

    # News
    news = (await db.execute(
        select(News)
        .where(News.stock_id == stock.id)
        .order_by(desc(News.published_at))
        .limit(10)
    )).scalars().all()

    news_dicts = [
        {"title": n.title_cn or n.title,
         "title_en": n.title,
         "url": n.url, "source": n.source,
         "published_at": n.published_at.strftime("%Y-%m-%d %H:%M"),
         "summary": n.summary_cn or n.summary}
        for n in news
    ]

    # Analyst ratings
    ratings = (await db.execute(
        select(AnalystRating).where(AnalystRating.ticker == ticker.upper())
    )).scalar_one_or_none()

    ratings_dict = {}
    if ratings:
        ratings_dict = {
            "target_high": ratings.target_high,
            "target_low": ratings.target_low,
            "target_mean": ratings.target_mean,
            "strong_buy": ratings.strong_buy or 0,
            "buy": ratings.buy or 0,
            "hold": ratings.hold or 0,
            "sell": ratings.sell or 0,
            "strong_sell": ratings.strong_sell or 0,
            "short_interest": ratings.short_interest,
            "next_earnings": ratings.next_earnings.isoformat() if ratings.next_earnings else None,
            "pe_ratio": ratings.pe_ratio,
            "ps_ratio": ratings.ps_ratio,
            "week52_high": ratings.week52_high,
            "week52_low": ratings.week52_low,
        }

    # Insider transactions
    insiders = (await db.execute(
        select(InsiderTransaction)
        .where(InsiderTransaction.ticker == ticker.upper())
        .order_by(desc(InsiderTransaction.filing_date))
        .limit(10)
    )).scalars().all()

    TX_CODES = {
        "P": "买入", "S": "卖出", "M": "期权行权", "A": "授予",
        "F": "缴税卖出", "G": "赠与", "D": "处置", "J": "其他",
    }
    insider_dicts = [
        {
            "name": t.name,
            "change": t.change,
            "share": t.share,
            "filing_date": t.filing_date.isoformat() if t.filing_date else "",
            "action": TX_CODES.get(t.transaction_code, t.transaction_code or "—"),
            "price": t.transaction_price,
        }
        for t in insiders
    ]

    # Slow yfinance data is populated by a background job and read from cache here.
    fundamentals = cached.get("fundamentals")

    # Money flow analysis
    money_flow = None
    if price_dicts and len(price_dicts) >= 21:
        money_flow = analyze_money_flow(price_dicts)

    beta_data = cached.get("beta")

    # Catalyst info
    catalyst = None
    if stock.catalyst_date:
        from datetime import date as date_cls
        days_until = (stock.catalyst_date - date_cls.today()).days
        catalyst = {
            "date": stock.catalyst_date.isoformat(),
            "desc": stock.catalyst_desc or "",
            "days_until": days_until,
        }

    fa_result = cached.get("fa")
    principle_view = await build_stock_principle_view(db, stock)

    # Technical Analysis Engine
    ta_result = None
    if price_dicts and len(price_dicts) >= 5:
        ta_closes = [float(p["close"]) for p in price_dicts]
        ta_volumes = [int(p["volume"]) for p in price_dicts]
        ta_highs = [float(p["high"]) for p in price_dicts]
        ta_lows = [float(p["low"]) for p in price_dicts]
        ta_result = analyze_technicals(ticker.upper(), ta_closes, ta_volumes, ta_highs, ta_lows)

    return templates.TemplateResponse("stock_detail.html", {
        "request": request,
        "stock": {"ticker": stock.ticker, "name": stock.name,
                  "sector": stock.sector, "tag": stock.tag},
        "summary": summary,
        "prices": display_prices,
        "news": news_dicts,
        "ratings": ratings_dict,
        "insiders": insider_dicts,
        "period": period,
        "fundamentals": fundamentals,
        "money_flow": money_flow,
        "beta_data": beta_data,
        "catalyst": catalyst,
        "format_number": format_number,
        "ta": ta_result,
        "fa": fa_result,
        "enrichment": enrichment,
        "principles": PRINCIPLES,
        "check_items": CHECK_ITEMS,
        "principle_view": principle_view,
    })


@router.get("/api/stocks/{ticker}/enrichment")
async def get_stock_enrichment(ticker: str, db: AsyncSession = Depends(get_db)):
    ticker = ticker.upper()
    stock = (await db.execute(select(Stock).where(Stock.ticker == ticker))).scalar_one_or_none()
    if not stock:
        raise HTTPException(status_code=404, detail="Stock not found")

    cached = await load_enrichment(db, ticker)
    if is_refreshing(ticker):
        cached["status"] = "refreshing"
    elif cached["stale"]:
        cached["status"] = "stale" if cached["payload"] else "missing"
    return cached


@router.post("/api/stocks/{ticker}/enrichment", status_code=202)
async def refresh_stock_enrichment(
    ticker: str,
    force: bool = False,
    db: AsyncSession = Depends(get_db),
):
    ticker = ticker.upper()
    stock = (await db.execute(select(Stock).where(Stock.ticker == ticker))).scalar_one_or_none()
    if not stock:
        raise HTTPException(status_code=404, detail="Stock not found")

    cached = await load_enrichment(db, ticker)
    if not force and not cached["stale"]:
        return {"status": "ready", "cache": cached}

    scheduled = schedule_refresh(ticker, force)
    return {"status": "refreshing", "scheduled": scheduled, "cache": cached}


@router.post("/api/stocks")
async def add_stock(
    ticker: str = Form(...),
    tag: str = Form(None),
    db: AsyncSession = Depends(get_db),
):
    ticker = ticker.upper().strip()

    existing = (await db.execute(
        select(Stock).where(Stock.ticker == ticker)
    )).scalar_one_or_none()
    if existing:
        return RedirectResponse(url="/", status_code=303)

    details = await fetch_company_bundle(ticker)
    name = details.get("name") or ticker
    sector = details.get("sector")

    stock = Stock(ticker=ticker, name=name, sector=sector, tag=tag or None)
    db.add(stock)
    await db.commit()

    try:
        await backfill_stock(ticker)
    except Exception:
        pass

    return RedirectResponse(url="/", status_code=303)


@router.post("/api/stocks/{ticker}/delete")
async def delete_stock(ticker: str, db: AsyncSession = Depends(get_db)):
    stock = (await db.execute(
        select(Stock).where(Stock.ticker == ticker.upper())
    )).scalar_one_or_none()
    if stock:
        review = await db.get(StockPrincipleReview, stock.ticker)
        if review:
            await db.delete(review)
        await db.delete(stock)
        await db.commit()
    return RedirectResponse(url="/", status_code=303)


@router.post("/api/stocks/{ticker}/sync")
async def manual_sync(ticker: str):
    await sync_stock_data(ticker.upper(), days=30)
    return RedirectResponse(url=f"/stock/{ticker.upper()}", status_code=303)
