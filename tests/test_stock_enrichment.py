import asyncio
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config import STOCK_ENRICHMENT_TTL_SECONDS
from app.database import Base
from app.models import StockEnrichment
from app.services import stock_enrichment
from app.services.stock_enrichment import _decode_row, load_enrichment, refresh_enrichment


def _utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def test_decode_missing_enrichment_is_stale():
    result = _decode_row(None)

    assert result["status"] == "missing"
    assert result["payload"] is None
    assert result["stale"] is True


def test_decode_fresh_enrichment_is_ready():
    row = StockEnrichment(
        ticker="AAPL",
        payload='{"quote": {"price": 200}}',
        refreshed_at=_utcnow(),
    )

    result = _decode_row(row)

    assert result["status"] == "ready"
    assert result["payload"]["quote"]["price"] == 200
    assert result["stale"] is False


def test_decode_expired_enrichment_is_stale():
    row = StockEnrichment(
        ticker="AAPL",
        payload='{"quote": {"price": 200}}',
        refreshed_at=_utcnow() - timedelta(seconds=STOCK_ENRICHMENT_TTL_SECONDS + 1),
    )

    result = _decode_row(row)

    assert result["status"] == "stale"
    assert result["payload"]["quote"]["price"] == 200
    assert result["stale"] is True


def test_decode_corrupt_payload_is_stale():
    row = StockEnrichment(
        ticker="AAPL",
        payload="not-json",
        refreshed_at=_utcnow(),
    )

    result = _decode_row(row)

    assert result["status"] == "stale"
    assert result["payload"] is None


def test_refresh_enrichment_persists_combined_payload():
    async def run_check():
        engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        session_factory = async_sessionmaker(engine, expire_on_commit=False)
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

        bundle = {"fundamentals": {"ticker": "AAPL"}, "fa": {"fundamentalScore": 80}}
        with (
            patch.object(stock_enrichment, "async_session", session_factory),
            patch.object(stock_enrichment, "_fetch_yfinance_bundle", return_value=bundle),
            patch.object(
                stock_enrichment.market,
                "fetch_quote",
                AsyncMock(return_value={"ticker": "AAPL", "price": 200}),
            ),
            patch.object(
                stock_enrichment,
                "calc_beta",
                AsyncMock(return_value={"ticker": "AAPL", "beta": 1.2}),
            ),
        ):
            refreshed = await refresh_enrichment("AAPL", force=True)
            async with session_factory() as session:
                cached = await load_enrichment(session, "AAPL")

        await engine.dispose()

        assert refreshed["status"] == "ready"
        assert cached["status"] == "ready"
        assert cached["payload"]["quote"]["price"] == 200
        assert cached["payload"]["beta"]["beta"] == 1.2
        assert cached["payload"]["fa"]["fundamentalScore"] == 80

    asyncio.run(run_check())


def test_partial_refresh_preserves_previous_successful_fields():
    async def run_check():
        engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        session_factory = async_sessionmaker(engine, expire_on_commit=False)
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

        async with session_factory() as session:
            session.add(
                StockEnrichment(
                    ticker="AAPL",
                    payload='{"fundamentals": {"ticker": "AAPL", "old": true}, "fa": {"fundamentalScore": 70}, "quote": {"price": 190}}',
                    refreshed_at=_utcnow() - timedelta(seconds=STOCK_ENRICHMENT_TTL_SECONDS + 1),
                )
            )
            await session.commit()

        with (
            patch.object(stock_enrichment, "async_session", session_factory),
            patch.object(
                stock_enrichment,
                "_fetch_yfinance_bundle",
                side_effect=RuntimeError("yfinance unavailable"),
            ),
            patch.object(
                stock_enrichment.market,
                "fetch_quote",
                AsyncMock(return_value={"ticker": "AAPL", "price": 201}),
            ),
            patch.object(
                stock_enrichment,
                "calc_beta",
                AsyncMock(side_effect=RuntimeError("beta unavailable")),
            ),
        ):
            refreshed = await refresh_enrichment("AAPL", force=True)
            async with session_factory() as session:
                cached = await load_enrichment(session, "AAPL")

        await engine.dispose()

        assert refreshed["status"] == "partial"
        assert cached["payload"]["fundamentals"]["old"] is True
        assert cached["payload"]["fa"]["fundamentalScore"] == 70
        assert cached["payload"]["quote"]["price"] == 201

    asyncio.run(run_check())
