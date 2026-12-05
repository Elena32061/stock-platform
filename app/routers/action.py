"""
Action Dashboard — Market Regime Engine frontend.

Uses the regime service to determine offensive/balanced/defensive positioning,
then shows holdings with Beta-based recommendations.
"""
from __future__ import annotations
import asyncio
import logging

from fastapi import APIRouter, Request, Depends
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app import config
from app.database import get_db
from app.models import CashBalance, DailyPrice, Holding, Stock
from app.services import market
from app.services.regime import analyze_market_regime
from app.services.beta import calc_beta_batch

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")
logger = logging.getLogger(__name__)


def _calc_volume_ratio(chart_data: dict) -> float | None:
    """Extract volume ratio (today / 20d avg) from market chart data."""
    result = chart_data.get("chart", {}).get("result", [])
    if not result:
        return None
    volumes = result[0].get("indicators", {}).get("quote", [{}])[0].get("volume", [])
    volumes = [v for v in volumes if v is not None]
    if len(volumes) < 21:
        return None
    today_vol = volumes[-1]
    avg_20 = sum(volumes[-21:-1]) / 20
    if avg_20 == 0:
        return None
    return today_vol / avg_20


def _holding_advice(regime: str, beta: float | None, change_pct: float | None) -> dict:
    """Generate per-holding advice based on regime and beta."""
    b = beta if beta is not None else 1.0
    chg = change_pct if change_pct is not None else 0.0

    if regime == "offensive":
        if b >= 5:
            if chg <= -4:
                return {"action": "分批加仓", "tone": "green", "detail": f"高Beta({b:.1f})回调{chg:.1f}%，可分批加仓"}
            elif chg >= 8:
                return {"action": "不追高", "tone": "gold", "detail": f"涨{chg:.1f}%，不追高等回调"}
            else:
                return {"action": "持有偏多", "tone": "green", "detail": f"高Beta({b:.1f})进攻模式下积极持有"}
        elif b >= 2:
            return {"action": "持有", "tone": "green", "detail": f"核心仓({b:.1f}x)正常持有"}
        else:
            return {"action": "底仓持有", "tone": "neutral", "detail": f"低Beta({b:.1f})防守底仓"}
    elif regime == "defensive":
        if b >= 5:
            return {"action": "减仓/观察", "tone": "red", "detail": f"高Beta({b:.1f})防守下减仓或只留底仓"}
        elif b >= 2:
            return {"action": "收缩仓位", "tone": "gold", "detail": f"核心仓({b:.1f}x)适当缩仓"}
        else:
            return {"action": "防守持有", "tone": "green", "detail": f"低Beta({b:.1f})继续持有"}
    else:  # balanced
        if b >= 5:
            if chg <= -4:
                return {"action": "试探加仓", "tone": "gold", "detail": f"高Beta({b:.1f})回调{chg:.1f}%，可小仓试探"}
            else:
                return {"action": "观察为主", "tone": "neutral", "detail": f"高Beta({b:.1f})平衡模式下观察"}
        elif b >= 2:
            return {"action": "持有", "tone": "green", "detail": f"核心仓({b:.1f}x)正常持有"}
        else:
            return {"action": "持有", "tone": "green", "detail": f"低Beta({b:.1f})继续持有"}


async def _safe_fetch_quote(ticker: str) -> tuple[dict | None, dict]:
    try:
        quote, meta = await asyncio.wait_for(
            market.fetch_quote(ticker, include_meta=True),
            timeout=config.QUOTE_REQUEST_TIMEOUT_SECONDS,
        )
        return quote, meta
    except Exception as exc:
        logger.warning("Failed to fetch quote for %s (%s: %s)", ticker, type(exc).__name__, exc)
        return None, {
            "provider": "market",
            "source": "error",
            "cache_age_seconds": None,
            "error": str(exc),
            "error_type": type(exc).__name__,
        }


async def _safe_fetch_chart(ticker: str, *, range_: str, interval: str) -> tuple[dict | None, dict]:
    try:
        chart, meta = await asyncio.wait_for(
            market.fetch_chart(
                ticker,
                range_=range_,
                interval=interval,
                include_meta=True,
            ),
            timeout=config.QUOTE_REQUEST_TIMEOUT_SECONDS,
        )
        return chart, meta
    except Exception as exc:
        logger.warning(
            "Failed to fetch chart for %s %s/%s (%s: %s)",
            ticker,
            range_,
            interval,
            type(exc).__name__,
            exc,
        )
        return None, {
            "provider": "market",
            "source": "error",
            "cache_age_seconds": None,
            "error": str(exc),
            "error_type": type(exc).__name__,
        }


def _build_market_item(label: str, available: bool, meta: dict | None) -> dict:
    meta = meta or {}
    source = meta.get("source") or "error"
    cache_age = meta.get("cache_age_seconds")
    error_type = meta.get("error_type") or ("MissingValue" if not available else None)
    error = meta.get("error") or ("No usable market data" if not available else None)

    if available and source == "stale_cache":
        status = "warn"
    elif available:
        status = "ok"
    else:
        status = "error"

    return {
        "label": label,
        "status": status,
        "source": source,
        "cache_age_seconds": cache_age,
        "error": error,
        "error_type": error_type,
    }


def _summarize_market_fetch(items: list[dict]) -> dict:
    if all(item["status"] == "ok" for item in items):
        return {
            "level": "ok",
            "summary": "VIX收盘值、SPY报价和SPY日线数据均已就绪。",
            "items": items,
        }

    level = "error" if any(item["status"] == "error" for item in items) else "warn"
    parts: list[str] = []
    for item in items:
        if item["status"] == "warn":
            age = item.get("cache_age_seconds")
            age_text = f"{int(age)}秒前缓存" if age is not None else "缓存"
            parts.append(f"{item['label']}改用{age_text}")
        elif item["status"] == "error":
            parts.append(f"{item['label']}拉取失败({item.get('error_type') or 'Error'})")

    return {
        "level": level,
        "summary": "；".join(parts) if parts else "市场数据部分降级。",
        "items": items,
    }


@router.get("/action")
async def action_page(request: Request, db: AsyncSession = Depends(get_db)):
    # ── Fetch market data ──
    vix = None
    spy_price = None
    spy_change = None
    spy_above_ma200 = None
    volume_ratio = None
    spy_chart_ready = False

    (vix_quote, vix_meta), (spy_quote, spy_quote_meta), (spy_chart, spy_chart_meta) = await asyncio.gather(
        _safe_fetch_quote("^VIX"),
        _safe_fetch_quote("SPY"),
        _safe_fetch_chart("SPY", range_="1y", interval="1d"),
    )

    if vix_quote and vix_quote.get("price") is not None:
        vix = vix_quote["price"]

    if spy_quote:
        spy_price = spy_quote.get("price")
        spy_change = spy_quote.get("changePct")

    if spy_chart:
        result = spy_chart.get("chart", {}).get("result", [])
        if result:
            spy_chart_ready = True
            closes = result[0].get("indicators", {}).get("quote", [{}])[0].get("close", [])
            closes = [c for c in closes if c is not None]
            if len(closes) >= 200:
                ma200 = sum(closes[-200:]) / 200
                spy_above_ma200 = closes[-1] > ma200

            volume_ratio = _calc_volume_ratio(spy_chart)

    # ── Run Regime Engine ──
    regime_result = analyze_market_regime(
        vix=vix,
        spy_change_pct=spy_change,
        spy_above_ma200=spy_above_ma200,
        volume_ratio=volume_ratio,
    )
    market_fetch = _summarize_market_fetch([
        _build_market_item("VIX", vix is not None, vix_meta),
        _build_market_item("SPY报价", spy_price is not None, spy_quote_meta),
        _build_market_item("SPY日线", spy_chart_ready, spy_chart_meta),
    ])

    # ── Get holdings + Beta ──
    holdings = (await db.execute(select(Holding).order_by(Holding.ticker))).scalars().all()
    cash_row = (await db.execute(select(CashBalance).limit(1))).scalar_one_or_none()
    cash = cash_row.amount if cash_row else 0

    holding_items = []
    total_market_value = cash

    if holdings:
        tickers = [h.ticker for h in holdings]
        latest_dates = (
            select(Stock.ticker, func.max(DailyPrice.trade_date).label("trade_date"))
            .join(DailyPrice, DailyPrice.stock_id == Stock.id)
            .where(Stock.ticker.in_(tickers))
            .group_by(Stock.ticker)
            .subquery()
        )
        price_rows = await db.execute(
            select(Stock.ticker, DailyPrice.close)
            .join(DailyPrice, DailyPrice.stock_id == Stock.id)
            .join(
                latest_dates,
                (latest_dates.c.ticker == Stock.ticker)
                & (latest_dates.c.trade_date == DailyPrice.trade_date),
            )
        )
        stored_prices = {ticker: float(close) for ticker, close in price_rows.all()}

        try:
            beta_results = await asyncio.wait_for(
                calc_beta_batch(tickers),
                timeout=config.BETA_BATCH_TIMEOUT_SECONDS,
            )
        except asyncio.TimeoutError:
            logger.warning("Beta batch timed out after %.1fs for %d tickers", config.BETA_BATCH_TIMEOUT_SECONDS, len(tickers))
            beta_results = []
        beta_map = {r["ticker"]: r for r in beta_results}

        for h in holdings:
            br = beta_map.get(h.ticker, {})
            stored_price = stored_prices.get(h.ticker)
            price = br.get("price") or stored_price or h.avg_cost
            price_source = "live" if br.get("price") else "stored" if stored_price else "estimated"
            change_pct = br.get("changePct")
            beta_val = br.get("beta")
            market_value = price * h.shares
            total_market_value += market_value

            advice = _holding_advice(regime_result["regime"], beta_val, change_pct)

            holding_items.append({
                "ticker": h.ticker, "shares": h.shares, "avg_cost": h.avg_cost,
                "price": price, "change_pct": change_pct, "beta": beta_val,
                "price_source": price_source,
                "market_value": round(market_value, 2),
                "volatility": br.get("volatility"), **advice,
            })

        holding_items.sort(key=lambda x: x.get("beta") or 0, reverse=True)

    for item in holding_items:
        item["weight"] = round(item["market_value"] / total_market_value * 100, 1) if total_market_value else 0
    cash_weight = round(cash / total_market_value * 100, 1) if total_market_value else 0

    # Weighted portfolio beta
    weighted_beta = sum(
        (item.get("weight", 0) / 100) * (item.get("beta") or 1.0) for item in holding_items
    )
    stress_drop = round(weighted_beta * -2, 1)

    return templates.TemplateResponse("action.html", {
        "request": request,
        "regime": regime_result,
        "holdings": holding_items,
        "cash": cash, "cash_weight": cash_weight,
        "total_value": round(total_market_value, 2),
        "weighted_beta": round(weighted_beta, 2),
        "stress_drop": stress_drop,
        "spy_price": spy_price, "spy_change": spy_change,
        "vix": round(vix, 2) if vix else None,
        "volume_ratio": round(volume_ratio, 2) if volume_ratio else None,
        "market_fetch": market_fetch,
    })
