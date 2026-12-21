import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.database import Base, get_db
from app.main import app
from app.models import Stock
from app.services.principles import (
    PRINCIPLES,
    evaluate_fundamentals,
    metrics_from_timeseries,
    metrics_from_yahoo_info,
)


EXACT_LINES = [
    "只用亏得起、不会影响日常生活的钱去投资。",
    "自己做研究，不要只听专业人士或大众给的消息。",
    "从日常生活里找灵感，比如工作、逛店或家里常用的产品。",
    "明确自己为什么持有这只股票；如果没办法用几句简单的话讲清楚，就说明还不够了解。",
    "关注生意本身（盈利、增速和负债），而不是每天的股价涨跌。",
    "一定要查资产负债表，高负债很容易把小问题放大成重创。",
    "比起增速过快的公司，更偏爱每年稳健增长约 20%–25% 的公司。",
    "热门行业里的热门股——大家都在追的往往已经很贵了。",
    "孤注一掷的冷门博弈（long shots），以及把大笔钱投向主业无关业务的公司。",
    "只要业务还在持续变好，就耐心拿住。",
    "卖出是因为公司的基本面故事变了，而不是因为某条新闻标题。",
    "忽略短期波动，拉长时间看，股价终究跟着盈利走。",
]


def test_principles_keep_exact_chinese_wording():
    texts = [item for section in PRINCIPLES for item in section["items"]]
    assert texts == EXACT_LINES
    assert [section["title"] for section in PRINCIPLES] == [
        "1. 投资前",
        "2. 寻找标的",
        "3. 看公司基本面",
        "4. 避开什么",
        "5. 何时持有或卖出",
    ]


def test_evaluate_fundamentals_uses_real_metrics():
    result = evaluate_fundamentals({
        "net_margin": 18.5,
        "revenue_growth": 22.0,
        "earnings_growth": 21.0,
        "debt_to_equity": 0.4,
        "current_ratio": 1.8,
        "trailing_pe": 18.0,
        "price_to_sales": 3.2,
        "price": 50,
        "fifty_two_week_high": 80,
        "fifty_two_week_low": 40,
    })
    assert result["overall"] == "pass"
    by_key = {item["key"]: item for item in result["checks"]}
    assert by_key["profitability"]["status"] == "pass"
    assert "18.5%" in by_key["profitability"]["value"]
    assert by_key["growth"]["status"] == "pass"
    assert "22.0%" in by_key["growth"]["value"]
    assert by_key["balance_sheet"]["status"] == "pass"
    assert by_key["valuation_heat"]["status"] == "pass"


def test_evaluate_fundamentals_handles_missing_fields():
    result = evaluate_fundamentals({})
    assert result["overall"] == "na"
    assert all(item["status"] == "na" for item in result["checks"])
    assert all(item["value"] == "N/A" for item in result["checks"])


def test_timeseries_metrics_use_reported_yahoo_values():
    payload = {
        "timeseries": {
            "result": [
                {"meta": {"type": ["annualOperatingRevenue"]}, "annualOperatingRevenue": [
                    {"asOfDate": "2024-09-30", "reportedValue": {"raw": 100}},
                    {"asOfDate": "2025-09-30", "reportedValue": {"raw": 122}},
                ]},
                {"meta": {"type": ["annualNetIncome"]}, "annualNetIncome": [
                    {"asOfDate": "2024-09-30", "reportedValue": {"raw": 20}},
                    {"asOfDate": "2025-09-30", "reportedValue": {"raw": 24.4}},
                ]},
                {"meta": {"type": ["annualTotalDebt"]}, "annualTotalDebt": [
                    {"asOfDate": "2025-09-30", "reportedValue": {"raw": 40}},
                ]},
                {"meta": {"type": ["annualStockholdersEquity"]}, "annualStockholdersEquity": [
                    {"asOfDate": "2025-09-30", "reportedValue": {"raw": 100}},
                ]},
                {"meta": {"type": ["annualCurrentAssets"]}, "annualCurrentAssets": [
                    {"asOfDate": "2025-09-30", "reportedValue": {"raw": 30}},
                ]},
                {"meta": {"type": ["annualCurrentLiabilities"]}, "annualCurrentLiabilities": [
                    {"asOfDate": "2025-09-30", "reportedValue": {"raw": 20}},
                ]},
                {"meta": {"type": ["annualPeRatio"]}, "annualPeRatio": [
                    {"asOfDate": "2025-09-30", "reportedValue": {"raw": 18.2}},
                ]},
            ]
        }
    }
    metrics = metrics_from_timeseries(payload)
    assert metrics["revenue_growth"] == 22.0
    assert metrics["earnings_growth"] == 22.0
    assert metrics["net_margin"] == 20.0
    assert metrics["debt_to_equity"] == 0.4
    assert metrics["current_ratio"] == 1.5
    assert metrics["trailing_pe"] == 18.2
    scored = evaluate_fundamentals(metrics)
    assert scored["checks"][1]["status"] == "pass"


def test_yahoo_info_converts_ratios_and_percent_debt():
    metrics = metrics_from_yahoo_info({
        "profitMargins": 0.185,
        "revenueGrowth": 0.22,
        "earningsGrowth": 0.21,
        "debtToEquity": 45.0,
        "currentRatio": 1.6,
        "trailingPE": 19.2,
        "priceToSalesTrailing12Months": 4.1,
        "currentPrice": 120,
        "fiftyTwoWeekHigh": 140,
        "fiftyTwoWeekLow": 90,
    })
    assert metrics["net_margin"] == 18.5
    assert metrics["revenue_growth"] == 22.0
    assert metrics["debt_to_equity"] == 0.45
    scored = evaluate_fundamentals(metrics)
    assert scored["checks"][0]["value"] != "N/A"


def _client_with_stock(tmp_path: Path, ticker: str = "AAPL"):
    db_path = tmp_path / "principles.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_path}")
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async def prepare():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with session_factory() as session:
            session.add(Stock(ticker=ticker, name="Apple Inc."))
            await session.commit()

    asyncio.run(prepare())

    async def override_get_db():
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    return engine


def test_principles_page_and_persisted_review(tmp_path: Path):
    engine = _client_with_stock(tmp_path)
    fake_metrics = {
        "net_margin": 24.0,
        "revenue_growth": 22.5,
        "earnings_growth": 20.0,
        "debt_to_equity": 0.5,
        "current_ratio": 1.5,
        "trailing_pe": 20.0,
        "price_to_sales": 5.0,
        "price": 180,
        "fifty_two_week_high": 200,
        "fifty_two_week_low": 140,
        "source": "Yahoo Finance",
    }
    try:
        with patch(
            "app.routers.principles.fetch_yahoo_metrics",
            new=AsyncMock(return_value=fake_metrics),
        ):
            with TestClient(app) as client:
                page = client.get("/principles")
                assert page.status_code == 200
                for line in EXACT_LINES:
                    assert line in page.text
                assert "净利率 24.0%" in page.text
                assert "营收 22.5%" in page.text

                missing = client.get("/api/principles/MSFT")
                assert missing.status_code == 404

                saved = client.post("/api/principles/AAPL", json={
                    "why_hold": "家里常用的产品，生意还在变好。",
                    "story_changed": True,
                    "story_note": "主业增速放缓。",
                    "status_before": "pass",
                    "status_search": "pass",
                    "status_fundamentals": "watch",
                    "status_avoid": "pass",
                    "status_hold": "watch",
                    "checks": {"before_0": True, "search_1": True},
                })
                assert saved.status_code == 200
                payload = saved.json()
                assert payload["why_hold"] == "家里常用的产品，生意还在变好。"
                assert payload["story_changed"] is True
                assert payload["checks"]["before_0"] is True

                again = client.get("/principles")
                assert "家里常用的产品，生意还在变好。" in again.text
                assert "主业增速放缓。" in again.text

                detail_api = client.get("/api/principles/AAPL")
                assert detail_api.status_code == 200
                assert detail_api.json()["review"]["why_hold"] == "家里常用的产品，生意还在变好。"
                assert detail_api.json()["auto"]["checks"][1]["value"] != "N/A"

                home = client.get("/")
                assert home.status_code == 200
                assert "投资原则" in home.text
                assert "家里常用的产品，生意还在变好。" in home.text

                detail = client.get("/stock/AAPL")
                assert detail.status_code == 200
                assert "为什么持有这只股票（几句简单的话）" in detail.text
                assert "家里常用的产品，生意还在变好。" in detail.text
                assert "净利率 24.0%" in detail.text
    finally:
        app.dependency_overrides.clear()
        asyncio.run(engine.dispose())


def test_principles_page_survives_missing_yahoo_fields(tmp_path: Path):
    engine = _client_with_stock(tmp_path, ticker="ZZZZ")
    try:
        with patch(
            "app.routers.principles.fetch_yahoo_metrics",
            new=AsyncMock(return_value={"source": "Yahoo Finance"}),
        ):
            with TestClient(app) as client:
                page = client.get("/principles")
                assert page.status_code == 200
                assert "N/A" in page.text
                assert "数据不足" in page.text
    finally:
        app.dependency_overrides.clear()
        asyncio.run(engine.dispose())
