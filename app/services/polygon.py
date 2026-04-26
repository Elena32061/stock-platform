import logging
from typing import Optional

import httpx

import app.config as config

logger = logging.getLogger(__name__)


async def get_daily_prices(ticker: str, from_date: str, to_date: str) -> list:
    """Fetch daily OHLCV data for a ticker between from_date and to_date (YYYY-MM-DD)."""
    url = f"{config.POLYGON_BASE_URL}/v2/aggs/ticker/{ticker}/range/1/day/{from_date}/{to_date}"
    params = {"apiKey": config.POLYGON_API_KEY, "adjusted": "true", "sort": "asc"}
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(url, params=params)
            response.raise_for_status()
            data = response.json()
            return data.get("results", [])
    except Exception as e:
        logger.error("get_daily_prices failed for %s: %s", ticker, e)
        return []


async def get_ticker_details(ticker: str) -> Optional[dict]:
    """Fetch company details (name, sector, etc.) for a ticker."""
    url = f"{config.POLYGON_BASE_URL}/v3/reference/tickers/{ticker}"
    params = {"apiKey": config.POLYGON_API_KEY}
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(url, params=params)
            response.raise_for_status()
            data = response.json()
            return data.get("results")
    except Exception as e:
        logger.error("get_ticker_details failed for %s: %s", ticker, e)
        return None


async def get_news(ticker: str, limit: int = 10) -> list:
    """Fetch recent news articles for a ticker."""
    url = f"{config.POLYGON_BASE_URL}/v2/reference/news"
    params = {"apiKey": config.POLYGON_API_KEY, "ticker": ticker, "limit": limit}
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(url, params=params)
            response.raise_for_status()
            data = response.json()
            return data.get("results", [])
    except Exception as e:
        logger.error("get_news failed for %s: %s", ticker, e)
        return []


async def get_financials(ticker: str) -> list:
    """Fetch the 4 most recent financial reports for a ticker."""
    url = f"{config.POLYGON_BASE_URL}/vX/reference/financials"
    params = {"apiKey": config.POLYGON_API_KEY, "ticker": ticker, "limit": 4}
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(url, params=params)
            response.raise_for_status()
            data = response.json()
            return data.get("results", [])
    except Exception as e:
        logger.error("get_financials failed for %s: %s", ticker, e)
        return []
