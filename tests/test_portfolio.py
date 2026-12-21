import asyncio
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.database import Base, get_db
from app.main import app
from app.models import CashBalance, Holding  # noqa: F401


def test_empty_portfolio_summary_returns_200(tmp_path: Path):
    db_path = tmp_path / "empty-portfolio.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_path}")
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async def prepare():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    asyncio.run(prepare())

    async def override_get_db():
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as client:
            response = client.get("/api/portfolio/summary")
        assert response.status_code == 200
        payload = response.json()
        assert payload["holdings"] == []
        assert payload["cash"] == 0
        assert payload["totalValue"] == 0
        assert payload["cashWeight"] == 0
    finally:
        app.dependency_overrides.clear()
        asyncio.run(engine.dispose())
