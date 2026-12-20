from fastapi import APIRouter, Request, Depends, HTTPException
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Alert
from app.services import lark

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


class AlertIn(BaseModel):
    ticker: str
    direction: str
    target_price: float
    message: str = ""


class AlertOut(BaseModel):
    id: int
    ticker: str
    direction: str
    target_price: float
    message: str
    active: bool
    class Config:
        from_attributes = True


# --- Page ---

@router.get("/alerts")
async def alerts_page(request: Request, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Alert).where(Alert.active == True).order_by(Alert.ticker))  # noqa: E712
    active_alerts = result.scalars().all()

    alerts = [
        {"id": a.id, "ticker": a.ticker, "direction": a.direction,
         "target_price": a.target_price, "message": a.message}
        for a in active_alerts
    ]

    # Triggered history
    hist_result = await db.execute(
        select(Alert).where(Alert.last_triggered.isnot(None)).order_by(Alert.last_triggered.desc())
    )
    history = [
        {"ticker": a.ticker, "direction": a.direction, "target_price": a.target_price,
         "message": a.message, "last_triggered": str(a.last_triggered)}
        for a in hist_result.scalars().all()
    ]

    return templates.TemplateResponse("alerts.html", {
        "request": request,
        "alerts": alerts,
        "history": history,
        "lark_configured": lark.is_configured(),
    })


# --- JSON API ---

@router.get("/api/alerts", response_model=list[AlertOut])
async def list_alerts(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Alert).where(Alert.active == True).order_by(Alert.ticker))  # noqa: E712
    return result.scalars().all()


@router.post("/api/alerts", response_model=AlertOut, status_code=201)
async def create_alert(data: AlertIn, db: AsyncSession = Depends(get_db)):
    if data.direction not in ("above", "below"):
        raise HTTPException(status_code=400, detail="direction must be 'above' or 'below'")
    alert = Alert(ticker=data.ticker.upper(), direction=data.direction, target_price=data.target_price, message=data.message)
    db.add(alert)
    await db.commit()
    await db.refresh(alert)
    return alert


@router.delete("/api/alerts/{alert_id}", status_code=204)
async def delete_alert(alert_id: int, db: AsyncSession = Depends(get_db)):
    alert = await db.get(Alert, alert_id)
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    await db.delete(alert)
    await db.commit()


@router.get("/api/alerts/history")
async def alert_history(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Alert).where(Alert.last_triggered.isnot(None)).order_by(Alert.last_triggered.desc())
    )
    return [
        {"id": a.id, "ticker": a.ticker, "direction": a.direction,
         "targetPrice": a.target_price, "message": a.message, "lastTriggered": str(a.last_triggered)}
        for a in result.scalars().all()
    ]


@router.post("/api/alerts/test-lark")
async def test_lark():
    if not lark.is_configured():
        return {"status": "skipped", "message": "Lark webhook is not configured"}
    sent = await lark.send_message("Stock Platform Lark 连接测试成功。")
    if sent:
        return {"status": "ok", "message": "Lark message sent"}
    raise HTTPException(status_code=502, detail="Failed to send Lark message. Check LARK_WEBHOOK_URL.")
