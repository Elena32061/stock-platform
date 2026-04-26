import sys
import time
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import YAHOO_CACHE_TTL
from app.services import yahoo


class _FailingAsyncClient:
    def __init__(self, *args, **kwargs):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def get(self, *args, **kwargs):
        raise httpx.ConnectError("network down")


class YahooServiceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        yahoo._cache.clear()

    async def test_fetch_chart_uses_stale_cache_when_network_fails(self):
        cache_key = "SPY:1y:1d"
        cached_data = {"chart": {"result": [{"meta": {}, "indicators": {"quote": [{"close": [1, 2, 3]}]}}]}}
        yahoo._cache[cache_key] = (time.time() - (YAHOO_CACHE_TTL + 5), cached_data)

        with patch("app.services.yahoo.httpx.AsyncClient", _FailingAsyncClient):
            data, meta = await yahoo.fetch_chart("SPY", include_meta=True)

        self.assertEqual(data, cached_data)
        self.assertEqual(meta["source"], "stale_cache")
        self.assertEqual(meta["error_type"], "ConnectError")
        self.assertIsNotNone(meta["cache_age_seconds"])

    async def test_fetch_quote_preserves_chart_meta(self):
        sample_chart = {
            "chart": {
                "result": [{
                    "meta": {
                        "regularMarketPrice": 110.0,
                        "previousClose": 100.0,
                        "currency": "USD",
                        "exchangeName": "NYSE",
                    }
                }]
            }
        }
        sample_meta = {
            "provider": "yahoo",
            "source": "network",
            "cache_age_seconds": 0.0,
            "error": None,
            "error_type": None,
        }

        with patch("app.services.yahoo.fetch_chart", AsyncMock(return_value=(sample_chart, sample_meta))):
            quote, meta = await yahoo.fetch_quote("SPY", include_meta=True)

        self.assertEqual(quote["price"], 110.0)
        self.assertEqual(quote["changePct"], 10.0)
        self.assertEqual(meta["source"], "network")
        self.assertIsNone(meta["error"])


if __name__ == "__main__":
    unittest.main()
