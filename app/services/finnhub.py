from __future__ import annotations
import logging
from typing import Optional

import httpx

import app.config as config

logger = logging.getLogger(__name__)


async def _get(path: str, params: dict) -> Optional[dict | list]:
    """Shared GET helper — passes API key as query param (required for free tier)."""
    url = f"{config.FINNHUB_BASE_URL}{path}"
    params["token"] = config.FINNHUB_API_KEY
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(url, params=params)
            response.raise_for_status()
            return response.json()
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 403:
            logger.warning("Finnhub 403 for %s — endpoint may require paid plan", path)
        else:
            logger.error("Finnhub request failed for %s: %s", path, e)
        return None
    except Exception as e:
        logger.error("Finnhub request failed for %s: %s", path, e)
        return None


async def get_analyst_ratings(ticker: str) -> list:
    """Fetch analyst buy/sell/hold recommendations."""
    result = await _get("/stock/recommendation", {"symbol": ticker})
    return result if isinstance(result, list) else []


async def get_price_target(ticker: str) -> Optional[dict]:
    """Fetch analyst price target (may require paid plan)."""
    result = await _get("/stock/price-target", {"symbol": ticker})
    return result if isinstance(result, dict) else None


async def get_earnings_calendar(ticker: str) -> Optional[dict]:
    """Fetch upcoming earnings date."""
    result = await _get("/calendar/earnings", {"symbol": ticker})
    return result if isinstance(result, dict) else None


async def get_company_profile(ticker: str) -> Optional[dict]:
    """Fetch company profile (name, sector, etc.) — free tier."""
    result = await _get("/stock/profile2", {"symbol": ticker})
    return result if isinstance(result, dict) else None


async def get_insider_transactions(ticker: str) -> list:
    """Fetch recent insider transactions — free tier."""
    result = await _get("/stock/insider-transactions", {"symbol": ticker})
    if isinstance(result, dict):
        return result.get("data", [])
    return []


async def get_basic_metrics(ticker: str) -> Optional[dict]:
    """Fetch basic financials/metrics (PE, PS, 52w high/low, etc.) — free tier."""
    result = await _get("/stock/metric", {"symbol": ticker, "metric": "all"})
    if isinstance(result, dict):
        return result.get("metric")
    return None
