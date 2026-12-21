from __future__ import annotations
from datetime import datetime, date
from typing import Optional, List
from sqlalchemy import (
    String, Float, Integer, Boolean, DateTime, Date, Text,
    ForeignKey, UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


# ═══════════════════════════════════════════════════════════
# From 长线股票 — Portfolio & Trading
# ═══════════════════════════════════════════════════════════

class Holding(Base):
    __tablename__ = "holdings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticker: Mapped[str] = mapped_column(String(16), nullable=False)
    shares: Mapped[float] = mapped_column(Float, nullable=False)
    avg_cost: Mapped[float] = mapped_column(Float, nullable=False)
    added_at: Mapped[date] = mapped_column(Date, default=date.today)


class Trade(Base):
    __tablename__ = "trades"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticker: Mapped[str] = mapped_column(String(16), nullable=False)
    action: Mapped[str] = mapped_column(String(8), nullable=False)  # "buy" | "sell"
    shares: Mapped[float] = mapped_column(Float, nullable=False)
    price: Mapped[float] = mapped_column(Float, nullable=False)
    date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    note: Mapped[str] = mapped_column(Text, default="")


class CashBalance(Base):
    __tablename__ = "cash_balance"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    amount: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class SignalLog(Base):
    __tablename__ = "signal_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    mode: Mapped[str] = mapped_column(String(16), nullable=False)
    total_score: Mapped[int] = mapped_column(Integer, nullable=False)
    vix: Mapped[float] = mapped_column(Float, nullable=True)
    spy_change: Mapped[float] = mapped_column(Float, nullable=True)
    spy_above_ma200: Mapped[bool] = mapped_column(Boolean, nullable=True)
    fear_greed: Mapped[int] = mapped_column(Integer, nullable=True)
    fed_tone: Mapped[str] = mapped_column(String(16), nullable=True)
    catalyst_summary: Mapped[str] = mapped_column(Text, default="")


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticker: Mapped[str] = mapped_column(String(16), nullable=False)
    direction: Mapped[str] = mapped_column(String(8), nullable=False)  # "above" | "below"
    target_price: Mapped[float] = mapped_column(Float, nullable=False)
    message: Mapped[str] = mapped_column(Text, default="")
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    last_triggered: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


# ═══════════════════════════════════════════════════════════
# From stock-tracker — Market Data & Analysis
# ═══════════════════════════════════════════════════════════

class Stock(Base):
    __tablename__ = "stocks"

    id: Mapped[int] = mapped_column(primary_key=True)
    ticker: Mapped[str] = mapped_column(String(10), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(100))
    sector: Mapped[Optional[str]] = mapped_column(String(50))
    tag: Mapped[Optional[str]] = mapped_column(String(50))
    added_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    catalyst_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    catalyst_desc: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)

    prices: Mapped[List[DailyPrice]] = relationship(back_populates="stock", cascade="all, delete-orphan")
    news: Mapped[List[News]] = relationship(back_populates="stock", cascade="all, delete-orphan")


class DailyPrice(Base):
    __tablename__ = "daily_prices"
    __table_args__ = (UniqueConstraint("stock_id", "trade_date"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    stock_id: Mapped[int] = mapped_column(ForeignKey("stocks.id"), index=True)
    trade_date: Mapped[date] = mapped_column(Date, index=True)
    open: Mapped[float] = mapped_column(Float)
    high: Mapped[float] = mapped_column(Float)
    low: Mapped[float] = mapped_column(Float)
    close: Mapped[float] = mapped_column(Float)
    volume: Mapped[int] = mapped_column(Integer)
    vwap: Mapped[Optional[float]] = mapped_column(Float)

    stock: Mapped[Stock] = relationship(back_populates="prices")


class News(Base):
    __tablename__ = "news"

    id: Mapped[int] = mapped_column(primary_key=True)
    stock_id: Mapped[int] = mapped_column(ForeignKey("stocks.id"), index=True)
    title: Mapped[str] = mapped_column(String(300))
    url: Mapped[str] = mapped_column(String(500))
    source: Mapped[Optional[str]] = mapped_column(String(100))
    published_at: Mapped[datetime] = mapped_column(DateTime)
    summary: Mapped[Optional[str]] = mapped_column(Text)
    title_cn: Mapped[Optional[str]] = mapped_column(String(500))
    summary_cn: Mapped[Optional[str]] = mapped_column(Text)

    stock: Mapped[Stock] = relationship(back_populates="news")


class AnalystRating(Base):
    __tablename__ = "analyst_ratings"

    id: Mapped[int] = mapped_column(primary_key=True)
    ticker: Mapped[str] = mapped_column(String(10), index=True)
    target_high: Mapped[Optional[float]] = mapped_column(Float)
    target_low: Mapped[Optional[float]] = mapped_column(Float)
    target_mean: Mapped[Optional[float]] = mapped_column(Float)
    strong_buy: Mapped[Optional[int]] = mapped_column(Integer)
    buy: Mapped[Optional[int]] = mapped_column(Integer)
    hold: Mapped[Optional[int]] = mapped_column(Integer)
    sell: Mapped[Optional[int]] = mapped_column(Integer)
    strong_sell: Mapped[Optional[int]] = mapped_column(Integer)
    short_interest: Mapped[Optional[float]] = mapped_column(Float)
    next_earnings: Mapped[Optional[date]] = mapped_column(Date)
    pe_ratio: Mapped[Optional[float]] = mapped_column(Float)
    ps_ratio: Mapped[Optional[float]] = mapped_column(Float)
    week52_high: Mapped[Optional[float]] = mapped_column(Float)
    week52_low: Mapped[Optional[float]] = mapped_column(Float)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class InsiderTransaction(Base):
    __tablename__ = "insider_transactions"

    id: Mapped[int] = mapped_column(primary_key=True)
    ticker: Mapped[str] = mapped_column(String(10), index=True)
    name: Mapped[str] = mapped_column(String(200))
    share: Mapped[Optional[int]] = mapped_column(Integer)
    change: Mapped[Optional[int]] = mapped_column(Integer)
    filing_date: Mapped[Optional[date]] = mapped_column(Date)
    transaction_code: Mapped[Optional[str]] = mapped_column(String(10))
    transaction_price: Mapped[Optional[float]] = mapped_column(Float)
    source_id: Mapped[str] = mapped_column(String(100), unique=True)


class StockEnrichment(Base):
    """Persisted slow-moving analysis data used to keep page reads fast."""
    __tablename__ = "stock_enrichments"

    ticker: Mapped[str] = mapped_column(String(16), primary_key=True)
    payload: Mapped[str] = mapped_column(Text, default="{}")
    refreshed_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class StockPrincipleReview(Base):
    """Per-stock notes and checklist for the investment principles."""
    __tablename__ = "stock_principle_reviews"

    ticker: Mapped[str] = mapped_column(String(16), primary_key=True)
    why_hold: Mapped[str] = mapped_column(Text, default="")
    story_changed: Mapped[bool] = mapped_column(Boolean, default=False)
    story_note: Mapped[str] = mapped_column(Text, default="")
    status_before: Mapped[str] = mapped_column(String(8), default="watch")
    status_search: Mapped[str] = mapped_column(String(8), default="watch")
    status_fundamentals: Mapped[str] = mapped_column(String(8), default="watch")
    status_avoid: Mapped[str] = mapped_column(String(8), default="watch")
    status_hold: Mapped[str] = mapped_column(String(8), default="watch")
    checks_json: Mapped[str] = mapped_column(Text, default="{}")
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
