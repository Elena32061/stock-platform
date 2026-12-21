import asyncio
from unittest.mock import AsyncMock, patch

from app.services import market


def test_fetch_chart_uses_yahoo_only():
    sample = {"chart": {"result": [{"meta": {"regularMarketPrice": 10}}]}}

    async def run_check():
        with patch("app.services.market.yahoo.fetch_chart", AsyncMock(return_value=sample)) as yahoo_fetch:
            data = await market.fetch_chart("AAPL")
        assert data == sample
        yahoo_fetch.assert_awaited()

    asyncio.run(run_check())
