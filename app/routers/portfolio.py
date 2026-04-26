from datetime import datetime, date as date_type
from typing import Optional
from fastapi import APIRouter, Request, Depends, HTTPException
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Holding, Trade, CashBalance
from app.services import market

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


# --- Schemas ---

class HoldingIn(BaseModel):
    ticker: str
    shares: float
    avg_cost: float
    added_at: Optional[date_type] = None


class HoldingOut(BaseModel):
    id: int
    ticker: str
    shares: float
    avg_cost: float
    added_at: date_type
    class Config:
        from_attributes = True


class TradeIn(BaseModel):
    ticker: str
    action: str
    shares: float
    price: float
    note: str = ""


class TradeOut(BaseModel):
    id: int
    ticker: str
    action: str
    shares: float
    price: float
    date: datetime
    note: str
    class Config:
        from_attributes = True


class CashIn(BaseModel):
    amount: float


# --- Page ---

@router.get("/portfolio")
async def portfolio_page(request: Request, db: AsyncSession = Depends(get_db)):
    holdings = (await db.execute(select(Holding).order_by(Holding.ticker))).scalars().all()
    trades = (await db.execute(select(Trade).order_by(Trade.date.desc()).limit(50))).scalars().all()
    cash_row = (await db.execute(select(CashBalance).limit(1))).scalar_one_or_none()
    cash = cash_row.amount if cash_row else 0

    return templates.TemplateResponse("portfolio.html", {
        "request": request,
        "holdings": [{"id": h.id, "ticker": h.ticker, "shares": h.shares, "avg_cost": h.avg_cost, "added_at": h.added_at.isoformat()} for h in holdings],
        "trades": [{"id": t.id, "ticker": t.ticker, "action": t.action, "shares": t.shares, "price": t.price, "date": t.date.strftime("%Y-%m-%d %H:%M"), "note": t.note} for t in trades],
        "cash": cash,
    })


# --- JSON API ---

@router.get("/api/portfolio/holdings", response_model=list[HoldingOut])
async def list_holdings(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Holding).order_by(Holding.ticker))
    return result.scalars().all()


@router.post("/api/portfolio/holdings", response_model=HoldingOut, status_code=201)
async def add_holding(data: HoldingIn, db: AsyncSession = Depends(get_db)):
    holding = Holding(ticker=data.ticker.upper(), shares=data.shares, avg_cost=data.avg_cost, added_at=data.added_at or date_type.today())
    db.add(holding)
    await db.commit()
    await db.refresh(holding)
    return holding


@router.put("/api/portfolio/holdings/{holding_id}", response_model=HoldingOut)
async def update_holding(holding_id: int, data: HoldingIn, db: AsyncSession = Depends(get_db)):
    holding = await db.get(Holding, holding_id)
    if not holding:
        raise HTTPException(status_code=404, detail="Holding not found")
    holding.ticker = data.ticker.upper()
    holding.shares = data.shares
    holding.avg_cost = data.avg_cost
    if data.added_at:
        holding.added_at = data.added_at
    await db.commit()
    await db.refresh(holding)
    return holding


@router.delete("/api/portfolio/holdings/{holding_id}", status_code=204)
async def delete_holding(holding_id: int, db: AsyncSession = Depends(get_db)):
    holding = await db.get(Holding, holding_id)
    if not holding:
        raise HTTPException(status_code=404, detail="Holding not found")
    await db.delete(holding)
    await db.commit()


@router.get("/api/portfolio/trades", response_model=list[TradeOut])
async def list_trades(limit: int = 100, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Trade).order_by(Trade.date.desc()).limit(limit))
    return result.scalars().all()


@router.post("/api/portfolio/trades", response_model=TradeOut, status_code=201)
async def add_trade(data: TradeIn, db: AsyncSession = Depends(get_db)):
    trade = Trade(ticker=data.ticker.upper(), action=data.action, shares=data.shares, price=data.price, note=data.note)
    db.add(trade)
    await db.commit()
    await db.refresh(trade)
    return trade


@router.get("/api/portfolio/cash")
async def get_cash(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(CashBalance).limit(1))
    cash = result.scalar_one_or_none()
    return {"amount": cash.amount if cash else 0}


@router.post("/api/portfolio/cash")
async def update_cash(data: CashIn, db: AsyncSession = Depends(get_db)):
    await db.execute(delete(CashBalance))
    cash = CashBalance(amount=data.amount)
    db.add(cash)
    await db.commit()
    return {"amount": data.amount}


@router.get("/api/portfolio/summary")
async def portfolio_summary(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Holding))
    holdings = result.scalars().all()
    cash_result = await db.execute(select(CashBalance).limit(1))
    cash_row = cash_result.scalar_one_or_none()
    cash = cash_row.amount if cash_row else 0

    items = []
    total_market_value = cash

    for h in holdings:
        quote = None
        try:
            quote = await market.fetch_quote(h.ticker)
        except Exception:
            pass
        current_price = quote["price"] if quote and quote.get("price") else h.avg_cost
        market_value = current_price * h.shares
        cost_basis = h.avg_cost * h.shares
        pnl = market_value - cost_basis
        pnl_pct = (pnl / cost_basis * 100) if cost_basis else 0
        total_market_value += market_value
        items.append({
            "ticker": h.ticker, "shares": h.shares, "avgCost": h.avg_cost,
            "currentPrice": current_price, "marketValue": round(market_value, 2),
            "pnl": round(pnl, 2), "pnlPct": round(pnl_pct, 2),
            "changePct": quote.get("changePct") if quote else None,
        })

    for item in items:
        item["weight"] = round(item["marketValue"] / total_market_value * 100, 1) if total_market_value else 0

    return {
        "holdings": items, "cash": cash,
        "cashWeight": round(cash / total_market_value * 100, 1) if total_market_value else 0,
        "totalValue": round(total_market_value, 2),
    }
