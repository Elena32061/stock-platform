"""
Fundamentals service using yfinance for financial data.

Fetches quarterly financials: revenue, net income, gross margin,
operating cash flow, free cash flow, balance sheet items.
"""
from __future__ import annotations
import asyncio
import logging
from typing import Optional

logger = logging.getLogger(__name__)


async def get_fundamentals(ticker: str) -> Optional[dict]:
    """Fetch yfinance fundamentals without blocking the event loop."""
    return await asyncio.to_thread(_get_fundamentals_sync, ticker)


def _get_fundamentals_sync(ticker: str, stock=None) -> Optional[dict]:
    """Synchronous yfinance implementation shared by page and worker paths."""
    try:
        if stock is None:
            import yfinance as yf
            stock = yf.Ticker(ticker)

        result = {
            "ticker": ticker,
            "quarterly_financials": [],
            "balance_sheet": {},
            "info": {},
        }

        # Company info
        try:
            info = stock.info
            result["info"] = {
                "name": info.get("longName", ticker),
                "sector": info.get("sector"),
                "industry": info.get("industry"),
                "market_cap": info.get("marketCap"),
                "forward_pe": info.get("forwardPE"),
                "trailing_pe": info.get("trailingPE"),
                "price_to_book": info.get("priceToBook"),
                "dividend_yield": info.get("dividendYield"),
                "beta": info.get("beta"),
            }
        except Exception:
            pass

        # Quarterly income statement
        try:
            quarterly = stock.quarterly_income_stmt
            if quarterly is not None and not quarterly.empty:
                for col in quarterly.columns[:4]:  # Last 4 quarters
                    if hasattr(col, "year") and hasattr(col, "month"):
                        quarter = (int(col.month) - 1) // 3 + 1
                        quarter_label = f"{int(col.year)}-Q{quarter}"
                    else:
                        quarter_label = str(col)[:10]
                    q_data = {"quarter": quarter_label}

                    def _get(key):
                        try:
                            val = quarterly.loc[key, col]
                            return float(val) if val is not None else None
                        except (KeyError, TypeError):
                            return None

                    revenue = _get("Total Revenue")
                    cost = _get("Cost Of Revenue")
                    net_income = _get("Net Income")

                    q_data["revenue"] = revenue
                    q_data["net_income"] = net_income
                    q_data["gross_margin"] = round((revenue - cost) / revenue * 100, 1) if revenue and cost and revenue != 0 else None

                    result["quarterly_financials"].append(q_data)
        except Exception as e:
            logger.debug(f"quarterly_income_stmt failed for {ticker}: {e}")

        # Cash flow
        try:
            cf = stock.quarterly_cash_flow
            if cf is not None and not cf.empty:
                col = cf.columns[0]  # Most recent quarter

                def _get_cf(key):
                    try:
                        val = cf.loc[key, col]
                        return float(val) if val is not None else None
                    except (KeyError, TypeError):
                        return None

                result["cash_flow"] = {
                    "operating_cash_flow": _get_cf("Operating Cash Flow"),
                    "free_cash_flow": _get_cf("Free Cash Flow"),
                    "capital_expenditure": _get_cf("Capital Expenditure"),
                }
        except Exception as e:
            logger.debug(f"cash_flow failed for {ticker}: {e}")

        # Balance sheet
        try:
            bs = stock.quarterly_balance_sheet
            if bs is not None and not bs.empty:
                col = bs.columns[0]

                def _get_bs(key):
                    try:
                        val = bs.loc[key, col]
                        return float(val) if val is not None else None
                    except (KeyError, TypeError):
                        return None

                result["balance_sheet"] = {
                    "total_assets": _get_bs("Total Assets"),
                    "total_liabilities": _get_bs("Total Liabilities Net Minority Interest"),
                    "stockholders_equity": _get_bs("Stockholders Equity"),
                    "cash_and_equivalents": _get_bs("Cash And Cash Equivalents"),
                    "total_debt": _get_bs("Total Debt"),
                }
        except Exception as e:
            logger.debug(f"balance_sheet failed for {ticker}: {e}")

        return result

    except Exception as e:
        logger.error(f"get_fundamentals failed for {ticker}: {e}")
        return None


def format_number(value: float | None, prefix: str = "$") -> str:
    """Format large numbers for display (e.g., $1.23B, $456M)."""
    if value is None:
        return "N/A"
    abs_val = abs(value)
    sign = "-" if value < 0 else ""
    if abs_val >= 1e12:
        return f"{sign}{prefix}{abs_val / 1e12:.2f}T"
    elif abs_val >= 1e9:
        return f"{sign}{prefix}{abs_val / 1e9:.2f}B"
    elif abs_val >= 1e6:
        return f"{sign}{prefix}{abs_val / 1e6:.1f}M"
    elif abs_val >= 1e3:
        return f"{sign}{prefix}{abs_val / 1e3:.1f}K"
    else:
        return f"{sign}{prefix}{abs_val:.0f}"
