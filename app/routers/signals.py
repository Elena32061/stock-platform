from datetime import datetime, timedelta
from typing import Optional
from fastapi import APIRouter, Request, Depends
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import SignalLog

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


class SignalLogIn(BaseModel):
    mode: str
    total_score: int
    vix: Optional[float] = None
    spy_change: Optional[float] = None
    spy_above_ma200: Optional[bool] = None
    fear_greed: Optional[int] = None
    fed_tone: Optional[str] = None
    catalyst_summary: str = ""


class SignalLogOut(BaseModel):
    id: int
    date: datetime
    mode: str
    total_score: int
    vix: Optional[float]
    spy_change: Optional[float]
    spy_above_ma200: Optional[bool]
    fear_greed: Optional[int]
    fed_tone: Optional[str]
    catalyst_summary: str
    class Config:
        from_attributes = True


# --- Page ---

@router.get("/signals")
async def signals_page(request: Request, db: AsyncSession = Depends(get_db)):
    cutoff = datetime.utcnow() - timedelta(days=30)
    result = await db.execute(
        select(SignalLog).where(SignalLog.date >= cutoff).order_by(SignalLog.date.desc())
    )
    logs = result.scalars().all()

    signals = [
        {"id": s.id, "date": s.date.strftime("%Y-%m-%d %H:%M"), "mode": s.mode,
         "total_score": s.total_score, "vix": s.vix, "spy_change": s.spy_change,
         "fear_greed": s.fear_greed, "fed_tone": s.fed_tone, "catalyst_summary": s.catalyst_summary}
        for s in logs
    ]

    return templates.TemplateResponse("signals.html", {
        "request": request,
        "signals": signals,
    })


# --- JSON API ---

@router.post("/api/signals/log", response_model=SignalLogOut, status_code=201)
async def log_signal(data: SignalLogIn, db: AsyncSession = Depends(get_db)):
    entry = SignalLog(
        mode=data.mode, total_score=data.total_score, vix=data.vix,
        spy_change=data.spy_change, spy_above_ma200=data.spy_above_ma200,
        fear_greed=data.fear_greed, fed_tone=data.fed_tone,
        catalyst_summary=data.catalyst_summary,
    )
    db.add(entry)
    await db.commit()
    await db.refresh(entry)
    return entry


@router.get("/api/signals/history", response_model=list[SignalLogOut])
async def signal_history(days: int = 30, db: AsyncSession = Depends(get_db)):
    cutoff = datetime.utcnow() - timedelta(days=days)
    result = await db.execute(
        select(SignalLog).where(SignalLog.date >= cutoff).order_by(SignalLog.date.desc())
    )
    return result.scalars().all()


@router.get("/api/signals/stats")
async def signal_stats(days: int = 30, db: AsyncSession = Depends(get_db)):
    cutoff = datetime.utcnow() - timedelta(days=days)
    result = await db.execute(
        select(SignalLog.mode, func.count(SignalLog.id))
        .where(SignalLog.date >= cutoff)
        .group_by(SignalLog.mode)
    )
    mode_counts = {row[0]: row[1] for row in result.all()}
    total = sum(mode_counts.values())
    return {
        "days": days, "total": total, "modes": mode_counts,
        "distribution": {mode: round(count / total * 100, 1) if total else 0 for mode, count in mode_counts.items()},
    }
