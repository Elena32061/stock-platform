"""
JSON-only API endpoints: market quotes proxy + probability model.
"""
from __future__ import annotations
from typing import Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from app.services import market
from app.services.probability import calc_up_probability

router = APIRouter(prefix="/api")


# ── Quotes (market data proxy) ──

@router.get("/quotes/{ticker}")
async def get_chart(ticker: str, range: str = "1y", interval: str = "1d"):
    try:
        data = await market.fetch_chart(ticker, range_=range, interval=interval)
        return data
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Market data request failed: {e}")


@router.get("/quotes/{ticker}/quote")
async def get_quote(ticker: str):
    try:
        quote = await market.fetch_quote(ticker)
        if not quote:
            raise HTTPException(status_code=404, detail=f"No data for {ticker}")
        return quote
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Market data request failed: {e}")


# ── Probability Model ──

class ProbabilityRequest(BaseModel):
    tickers: list
    vix: Optional[float] = None
    spy_above_ma200: Optional[bool] = None
    fear_greed: int = 50
    catalysts: dict = {}


@router.post("/probability")
async def calc_probabilities(req: ProbabilityRequest):
    vix = req.vix
    spy_above_ma200 = req.spy_above_ma200

    if vix is None or spy_above_ma200 is None:
        try:
            vix_data = await market.fetch_quote("^VIX")
            if vix is None and vix_data and vix_data.get("price"):
                vix = vix_data["price"]
        except Exception:
            pass
        if vix is None:
            vix = 20.0

        if spy_above_ma200 is None:
            try:
                spy_chart = await market.fetch_chart("SPY", range_="1y", interval="1d")
                result = spy_chart.get("chart", {}).get("result", [])
                if result:
                    closes = result[0].get("indicators", {}).get("quote", [{}])[0].get("close", [])
                    closes = [c for c in closes if c is not None]
                    if len(closes) >= 200:
                        ma200 = sum(closes[-200:]) / 200
                        spy_above_ma200 = closes[-1] > ma200
            except Exception:
                pass
        if spy_above_ma200 is None:
            spy_above_ma200 = True

    results = []
    for ticker in req.tickers:
        try:
            chart_data = await market.fetch_chart(ticker, range_="1y", interval="1d")
            result = chart_data.get("chart", {}).get("result", [])
            if not result:
                results.append({"ticker": ticker, "error": "No chart data"})
                continue

            quote_data = result[0]
            indicators = quote_data.get("indicators", {})
            closes_raw = indicators.get("quote", [{}])[0].get("close", [])
            volumes_raw = indicators.get("quote", [{}])[0].get("volume", [])

            closes = []
            volumes = []
            for close_value, volume_value in zip(closes_raw, volumes_raw):
                if close_value is not None and volume_value is not None:
                    closes.append(float(close_value))
                    volumes.append(int(volume_value))

            if len(closes) < 30:
                results.append({"ticker": ticker, "error": "Insufficient data"})
                continue

            meta = quote_data.get("meta", {})
            price = meta.get("regularMarketPrice", closes[-1] if closes else None)
            prev_close = meta.get("previousClose")
            day_change = None
            if price and prev_close and prev_close != 0:
                day_change = round((price / prev_close - 1) * 100, 2)

            days_until = req.catalysts.get(ticker)

            prob = calc_up_probability(
                vix=vix, spy_above_ma200=spy_above_ma200, fear_greed=req.fear_greed,
                closes=closes, volumes=volumes, days_until_catalyst=days_until,
            )

            results.append({"ticker": ticker, "price": price, "dayChangePct": day_change, **prob})

        except Exception as e:
            results.append({"ticker": ticker, "error": str(e)})

    return {
        "market": {"vix": vix, "spyAboveMA200": spy_above_ma200, "fearGreed": req.fear_greed},
        "stocks": sorted(results, key=lambda x: x.get("probability", 0), reverse=True),
    }


@router.get("/probability/{ticker}")
async def single_probability(ticker: str, fear_greed: int = 50, catalyst_days: Optional[int] = None):
    req = ProbabilityRequest(
        tickers=[ticker], fear_greed=fear_greed,
        catalysts={ticker: catalyst_days} if catalyst_days is not None else {},
    )
    result = await calc_probabilities(req)
    stocks = result.get("stocks", [])
    if not stocks:
        raise HTTPException(status_code=404, detail="No data")
    return {**result["market"], **stocks[0]}
