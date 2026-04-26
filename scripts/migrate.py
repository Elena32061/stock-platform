"""
One-time migration script: imports data from both old projects into the unified database.

Source databases:
  1. stock-tracker:  ~/stock-tracker/data/tracker.db
  2. 长线股票:       ~/Desktop/长线股票/backend/data.db

Usage:
  cd ~/Desktop/stock-platform
  python3 scripts/migrate.py
"""
import sqlite3
import os
from pathlib import Path
from datetime import datetime

PLATFORM_DB = Path(__file__).resolve().parent.parent / "data" / "platform.db"

TRACKER_DB = Path.home() / "stock-tracker" / "data" / "tracker.db"
LONGTERM_DB = Path.home() / "Desktop" / "长线股票" / "backend" / "data.db"


def migrate_tracker(cursor_dst):
    """Migrate stock-tracker tables: stocks, daily_prices, news, analyst_ratings, insider_transactions."""
    if not TRACKER_DB.exists():
        print(f"  [SKIP] stock-tracker DB not found: {TRACKER_DB}")
        return

    conn = sqlite3.connect(TRACKER_DB)
    conn.row_factory = sqlite3.Row
    src = conn.cursor()

    # stocks
    rows = src.execute("SELECT * FROM stocks").fetchall()
    for r in rows:
        cursor_dst.execute(
            "INSERT OR IGNORE INTO stocks (id, ticker, name, sector, tag, added_at) VALUES (?, ?, ?, ?, ?, ?)",
            (r["id"], r["ticker"], r["name"], r["sector"], r["tag"], r["added_at"]),
        )
    print(f"  stocks: {len(rows)} rows")

    # daily_prices
    rows = src.execute("SELECT * FROM daily_prices").fetchall()
    for r in rows:
        cursor_dst.execute(
            "INSERT OR IGNORE INTO daily_prices (id, stock_id, trade_date, open, high, low, close, volume, vwap) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (r["id"], r["stock_id"], r["trade_date"], r["open"], r["high"], r["low"], r["close"], r["volume"], r["vwap"]),
        )
    print(f"  daily_prices: {len(rows)} rows")

    # news
    rows = src.execute("SELECT * FROM news").fetchall()
    for r in rows:
        cursor_dst.execute(
            "INSERT OR IGNORE INTO news (id, stock_id, title, url, source, published_at, summary, title_cn, summary_cn) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (r["id"], r["stock_id"], r["title"], r["url"], r["source"], r["published_at"], r["summary"], r["title_cn"], r["summary_cn"]),
        )
    print(f"  news: {len(rows)} rows")

    # analyst_ratings
    try:
        rows = src.execute("SELECT * FROM analyst_ratings").fetchall()
        for r in rows:
            cursor_dst.execute(
                "INSERT OR IGNORE INTO analyst_ratings (id, ticker, target_high, target_low, target_mean, strong_buy, buy, hold, sell, strong_sell, short_interest, next_earnings, pe_ratio, ps_ratio, week52_high, week52_low, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (r["id"], r["ticker"], r["target_high"], r["target_low"], r["target_mean"], r["strong_buy"], r["buy"], r["hold"], r["sell"], r["strong_sell"], r["short_interest"], r["next_earnings"], r["pe_ratio"], r["ps_ratio"], r["week52_high"], r["week52_low"], r["updated_at"]),
            )
        print(f"  analyst_ratings: {len(rows)} rows")
    except Exception as e:
        print(f"  analyst_ratings: skipped ({e})")

    # insider_transactions
    try:
        rows = src.execute("SELECT * FROM insider_transactions").fetchall()
        for r in rows:
            cursor_dst.execute(
                "INSERT OR IGNORE INTO insider_transactions (id, ticker, name, share, change, filing_date, transaction_code, transaction_price, source_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (r["id"], r["ticker"], r["name"], r["share"], r["change"], r["filing_date"], r["transaction_code"], r["transaction_price"], r["source_id"]),
            )
        print(f"  insider_transactions: {len(rows)} rows")
    except Exception as e:
        print(f"  insider_transactions: skipped ({e})")

    conn.close()


def migrate_longterm(cursor_dst):
    """Migrate 长���股票 tables: holdings, trades, cash_balance, signal_logs, alerts."""
    if not LONGTERM_DB.exists():
        print(f"  [SKIP] 长线股票 DB not found: {LONGTERM_DB}")
        return

    conn = sqlite3.connect(LONGTERM_DB)
    conn.row_factory = sqlite3.Row
    src = conn.cursor()

    for table in ["holdings", "trades", "cash_balance", "signal_logs", "alerts"]:
        try:
            rows = src.execute(f"SELECT * FROM {table}").fetchall()
            if not rows:
                print(f"  {table}: 0 rows")
                continue

            cols = rows[0].keys()
            placeholders = ", ".join(["?"] * len(cols))
            col_names = ", ".join(cols)

            for r in rows:
                cursor_dst.execute(
                    f"INSERT OR IGNORE INTO {table} ({col_names}) VALUES ({placeholders})",
                    tuple(r[c] for c in cols),
                )
            print(f"  {table}: {len(rows)} rows")
        except Exception as e:
            print(f"  {table}: skipped ({e})")

    conn.close()


def main():
    # Ensure the platform DB schema exists using sync SQLAlchemy
    print("Initializing platform database schema...")
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

    from sqlalchemy import create_engine
    from app.database import Base
    # Import models so they register with Base.metadata
    import app.models  # noqa: F401

    sync_url = f"sqlite:///{PLATFORM_DB}"
    engine = create_engine(sync_url)
    Base.metadata.create_all(engine)
    engine.dispose()
    print(f"Database: {PLATFORM_DB}\n")

    conn = sqlite3.connect(PLATFORM_DB)
    cursor = conn.cursor()

    print("Migrating from stock-tracker...")
    migrate_tracker(cursor)
    conn.commit()

    print("\nMigrating from 长线股票...")
    migrate_longterm(cursor)
    conn.commit()

    conn.close()
    print("\nMigration complete!")


if __name__ == "__main__":
    main()
