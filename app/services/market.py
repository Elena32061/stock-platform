from __future__ import annotations

from typing import Any

from app.services import vix, yahoo


async def fetch_chart(
    ticker: str,
    range_: str = "1y",
    interval: str = "1d",
    include_meta: bool = False,
) -> dict | tuple[dict, dict[str, Any]]:
    if ticker.upper() == "^VIX":
        return await vix.fetch_chart(ticker, range_=range_, interval=interval, include_meta=include_meta)
    return await yahoo.fetch_chart(ticker, range_=range_, interval=interval, include_meta=include_meta)


async def fetch_quote(
    ticker: str,
    include_meta: bool = False,
) -> dict | None | tuple[dict | None, dict[str, Any]]:
    if ticker.upper() == "^VIX":
        return await vix.fetch_quote(ticker, include_meta=include_meta)
    return await yahoo.fetch_quote(ticker, include_meta=include_meta)
