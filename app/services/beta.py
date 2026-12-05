"""
Beta calculation service.

Beta = Cov(stock_returns, spy_returns) / Var(spy_returns)
Uses 1-year daily close prices from the market data service.
"""
from __future__ import annotations
import asyncio
import math
from app import config
from app.services import market


def _daily_returns(closes: list[float]) -> list[float]:
    """Calculate daily percentage returns."""
    returns = []
    for i in range(1, len(closes)):
        if closes[i - 1] != 0:
            returns.append(closes[i] / closes[i - 1] - 1)
        else:
            returns.append(0.0)
    return returns


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _variance(values: list[float]) -> float:
    if len(values) < 2:
        return 0.0
    m = _mean(values)
    return sum((x - m) ** 2 for x in values) / (len(values) - 1)


def _covariance(a: list[float], b: list[float]) -> float:
    if len(a) < 2 or len(a) != len(b):
        return 0.0
    ma, mb = _mean(a), _mean(b)
    return sum((a[i] - ma) * (b[i] - mb) for i in range(len(a))) / (len(a) - 1)


def _stddev(values: list[float]) -> float:
    v = _variance(values)
    return math.sqrt(v) if v > 0 else 0.0


def calc_beta_from_closes(stock_closes: list[float], spy_closes: list[float]) -> dict:
    """
    Calculate Beta and related risk metrics from two aligned close-price series.

    Returns dict with: beta, volatility, big_days_5pct, big_days_10pct,
    max_gain, max_loss, above_ma200
    """
    if len(stock_closes) < 30 or len(spy_closes) < 30:
        return {"beta": None, "volatility": None, "error": "Insufficient data"}

    # Align lengths
    n = min(len(stock_closes), len(spy_closes))
    stock_closes = stock_closes[-n:]
    spy_closes = spy_closes[-n:]

    stock_ret = _daily_returns(stock_closes)
    spy_ret = _daily_returns(spy_closes)

    var_spy = _variance(spy_ret)
    if var_spy == 0:
        return {"beta": None, "volatility": None, "error": "Zero SPY variance"}

    cov = _covariance(stock_ret, spy_ret)
    beta = cov / var_spy

    # Annualized volatility
    vol = _stddev(stock_ret) * math.sqrt(252) * 100

    # Big move days
    big_5 = sum(1 for r in stock_ret if abs(r) >= 0.05)
    big_10 = sum(1 for r in stock_ret if abs(r) >= 0.10)

    # Max gain/loss
    max_gain = max(stock_ret) * 100 if stock_ret else 0
    max_loss = min(stock_ret) * 100 if stock_ret else 0

    # MA200
    above_ma200 = None
    if len(stock_closes) >= 200:
        ma200 = sum(stock_closes[-200:]) / 200
        above_ma200 = stock_closes[-1] > ma200

    return {
        "beta": round(beta, 2),
        "volatility": round(vol, 1),
        "big_days_5pct": big_5,
        "big_days_10pct": big_10,
        "max_gain": round(max_gain, 1),
        "max_loss": round(max_loss, 1),
        "above_ma200": above_ma200,
    }


def _extract_closes(chart_data: dict) -> list[float]:
    """Extract close prices from chart response."""
    result = chart_data.get("chart", {}).get("result", [])
    if not result:
        return []
    closes_raw = result[0].get("indicators", {}).get("quote", [{}])[0].get("close", [])
    return [float(c) for c in closes_raw if c is not None]


async def calc_beta(ticker: str) -> dict:
    """
    Calculate Beta for a single ticker against SPY.
    Fetches 1-year daily data from the market service.
    """
    try:
        stock_chart = await market.fetch_chart(ticker, range_="1y", interval="1d")
        spy_chart = await market.fetch_chart("SPY", range_="1y", interval="1d")

        stock_closes = _extract_closes(stock_chart)
        spy_closes = _extract_closes(spy_chart)

        result = calc_beta_from_closes(stock_closes, spy_closes)
        result["ticker"] = ticker
        return result
    except Exception as e:
        return {"ticker": ticker, "beta": None, "error": str(e)}


async def _calc_beta_batch_item(
    ticker: str,
    spy_closes: list[float],
    semaphore: asyncio.Semaphore,
) -> dict:
    try:
        async with semaphore:
            stock_chart, quote = await asyncio.gather(
                market.fetch_chart(ticker, range_="1y", interval="1d"),
                market.fetch_quote(ticker),
            )
        stock_closes = _extract_closes(stock_chart)
        result = calc_beta_from_closes(stock_closes, spy_closes)
        result["ticker"] = ticker

        if quote:
            result["price"] = quote.get("price")
            result["changePct"] = quote.get("changePct")

        return result
    except Exception as e:
        return {"ticker": ticker, "beta": None, "error": str(e)}


async def calc_beta_batch(tickers: list[str]) -> list[dict]:
    """Calculate Beta for multiple tickers. Fetches SPY once."""
    try:
        spy_chart = await market.fetch_chart("SPY", range_="1y", interval="1d")
        spy_closes = _extract_closes(spy_chart)
    except Exception:
        return [{"ticker": t, "beta": None, "error": "Failed to fetch SPY"} for t in tickers]

    semaphore = asyncio.Semaphore(max(config.BETA_BATCH_CONCURRENCY, 1))
    return await asyncio.gather(*(_calc_beta_batch_item(ticker, spy_closes, semaphore) for ticker in tickers))
