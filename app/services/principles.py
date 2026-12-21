"""Investment principles checklist and Yahoo-derived fundamental checks."""
from __future__ import annotations

import asyncio
import logging
import math
import time
from typing import Any
from urllib.parse import quote

logger = logging.getLogger(__name__)

PRINCIPLES = [
    {
        "id": "before",
        "title": "1. 投资前",
        "items": [
            "只用亏得起、不会影响日常生活的钱去投资。",
            "自己做研究，不要只听专业人士或大众给的消息。",
        ],
    },
    {
        "id": "search",
        "title": "2. 寻找标的",
        "items": [
            "从日常生活里找灵感，比如工作、逛店或家里常用的产品。",
            "明确自己为什么持有这只股票；如果没办法用几句简单的话讲清楚，就说明还不够了解。",
        ],
    },
    {
        "id": "fundamentals",
        "title": "3. 看公司基本面",
        "items": [
            "关注生意本身（盈利、增速和负债），而不是每天的股价涨跌。",
            "一定要查资产负债表，高负债很容易把小问题放大成重创。",
            "比起增速过快的公司，更偏爱每年稳健增长约 20%–25% 的公司。",
        ],
    },
    {
        "id": "avoid",
        "title": "4. 避开什么",
        "items": [
            "热门行业里的热门股——大家都在追的往往已经很贵了。",
            "孤注一掷的冷门博弈（long shots），以及把大笔钱投向主业无关业务的公司。",
        ],
    },
    {
        "id": "hold",
        "title": "5. 何时持有或卖出",
        "items": [
            "只要业务还在持续变好，就耐心拿住。",
            "卖出是因为公司的基本面故事变了，而不是因为某条新闻标题。",
            "忽略短期波动，拉长时间看，股价终究跟着盈利走。",
        ],
    },
]

CHECK_ITEMS = [
    {"id": f"{section['id']}_{idx}", "section": section["id"], "text": text}
    for section in PRINCIPLES
    for idx, text in enumerate(section["items"])
]

STATUS_VALUES = {"pass", "watch", "fail"}
STATUS_LABELS = {
    "pass": "通过",
    "watch": "观察",
    "fail": "未通过",
    "na": "数据不足",
}

MAX_TRACKED_FETCH = 12
FETCH_TIMEOUT_SECONDS = 8
FETCH_CONCURRENCY = 3


def _as_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(number) or math.isinf(number):
        return None
    return number


def _ratio_to_percent(value: Any) -> float | None:
    number = _as_float(value)
    if number is None:
        return None
    return number * 100


def _debt_ratio(value: Any) -> float | None:
    number = _as_float(value)
    if number is None:
        return None
    if abs(number) > 10:
        return number / 100
    return number


def _fmt_pct(value: float | None) -> str:
    if value is None:
        return "N/A"
    return f"{value:.1f}%"


def _fmt_num(value: float | None, digits: int = 2) -> str:
    if value is None:
        return "N/A"
    return f"{value:.{digits}f}"


def _check(key: str, label: str, status: str, value: str, detail: str) -> dict[str, str]:
    return {
        "key": key,
        "label": label,
        "status": status,
        "status_label": STATUS_LABELS.get(status, status),
        "value": value,
        "detail": detail,
    }


def merge_metrics(*parts: dict[str, Any] | None) -> dict[str, Any]:
    merged: dict[str, Any] = {"source": "Yahoo Finance"}
    for part in parts:
        if not part:
            continue
        for key, value in part.items():
            if key == "source":
                if value:
                    merged["source"] = value
                continue
            if merged.get(key) is None and value is not None:
                merged[key] = value
    return merged


def evaluate_fundamentals(metrics: dict[str, Any] | None) -> dict[str, Any]:
    """Score a stock against the principles using real metrics. Missing fields become N/A."""
    metrics = metrics or {}
    net_margin = _as_float(metrics.get("net_margin"))
    revenue_growth = _as_float(metrics.get("revenue_growth"))
    earnings_growth = _as_float(metrics.get("earnings_growth"))
    debt_to_equity = _debt_ratio(metrics.get("debt_to_equity"))
    current_ratio = _as_float(metrics.get("current_ratio"))
    trailing_pe = _as_float(metrics.get("trailing_pe"))
    price_to_sales = _as_float(metrics.get("price_to_sales"))
    price = _as_float(metrics.get("price"))
    high_52 = _as_float(metrics.get("fifty_two_week_high"))
    low_52 = _as_float(metrics.get("fifty_two_week_low"))

    if net_margin is None:
        profit = _check("profitability", "盈利", "na", "N/A", "Yahoo Finance 未返回净利率或盈利数据。")
    elif net_margin > 0:
        profit = _check("profitability", "盈利", "pass", f"净利率 {_fmt_pct(net_margin)}", "生意本身仍在盈利。")
    elif net_margin == 0:
        profit = _check("profitability", "盈利", "watch", f"净利率 {_fmt_pct(net_margin)}", "盈利接近盈亏平衡，需要继续观察。")
    else:
        profit = _check("profitability", "盈利", "fail", f"净利率 {_fmt_pct(net_margin)}", "当前仍在亏损，先看生意能否转好。")

    growth_value = revenue_growth if revenue_growth is not None else earnings_growth
    growth_label = "营收增速" if revenue_growth is not None else "盈利增速"
    extra = []
    if revenue_growth is not None:
        extra.append(f"营收 {_fmt_pct(revenue_growth)}")
    if earnings_growth is not None:
        extra.append(f"盈利 {_fmt_pct(earnings_growth)}")
    growth_display = " · ".join(extra) if extra else "N/A"
    if growth_value is None:
        growth = _check("growth", "稳健增速", "na", "N/A", "Yahoo Finance 未返回营收或盈利增速。")
    elif 20 <= growth_value <= 25:
        growth = _check("growth", "稳健增速", "pass", growth_display, f"{growth_label}落在约 20%–25% 的稳健区间。")
    elif 10 <= growth_value < 20 or 25 < growth_value <= 40:
        growth = _check("growth", "稳健增速", "watch", growth_display, f"{growth_label}偏离 20%–25% 的偏好区间，先观察是否可持续。")
    elif growth_value > 40:
        growth = _check("growth", "稳健增速", "fail", growth_display, "增速过快，需要确认是否只是短期冲高。")
    else:
        growth = _check("growth", "稳健增速", "fail", growth_display, "增速偏弱或为负，生意没有在稳健变好。")

    debt_bits = []
    if debt_to_equity is not None:
        debt_bits.append(f"负债权益比 {_fmt_num(debt_to_equity)}")
    if current_ratio is not None:
        debt_bits.append(f"流动比率 {_fmt_num(current_ratio)}")
    debt_display = " · ".join(debt_bits) if debt_bits else "N/A"
    if debt_to_equity is None and current_ratio is None:
        debt = _check("balance_sheet", "资产负债表", "na", "N/A", "Yahoo Finance 未返回负债或流动性数据。")
    elif debt_to_equity is not None and debt_to_equity > 1.5:
        debt = _check("balance_sheet", "资产负债表", "fail", debt_display, "负债偏高，小问题更容易被放大。")
    elif (debt_to_equity is not None and debt_to_equity > 0.8) or (current_ratio is not None and current_ratio < 1.2):
        debt = _check("balance_sheet", "资产负债表", "watch", debt_display, "杠杆或流动性需要继续核对资产负债表。")
    else:
        debt = _check("balance_sheet", "资产负债表", "pass", debt_display, "负债和流动性看起来可控。")

    heat_bits = []
    if trailing_pe is not None:
        heat_bits.append(f"市盈率 {_fmt_num(trailing_pe, 1)}")
    if price_to_sales is not None:
        heat_bits.append(f"市销率 {_fmt_num(price_to_sales, 1)}")
    range_pct = None
    if price is not None and high_52 is not None and low_52 is not None and high_52 > low_52:
        range_pct = (price - low_52) / (high_52 - low_52) * 100
        heat_bits.append(f"52周位置 {range_pct:.0f}%")
    heat_display = " · ".join(heat_bits) if heat_bits else "N/A"
    if trailing_pe is None and price_to_sales is None and range_pct is None:
        heat = _check("valuation_heat", "估值热度", "na", "N/A", "Yahoo Finance 未返回估值数据。")
    elif (trailing_pe is not None and trailing_pe > 40) or (
        range_pct is not None and range_pct >= 90 and (trailing_pe or 0) > 30
    ):
        heat = _check("valuation_heat", "估值热度", "fail", heat_display, "估值或价格位置偏热，热门股往往已经不便宜。")
    elif (
        (trailing_pe is not None and trailing_pe > 25)
        or (price_to_sales is not None and price_to_sales > 8)
        or (range_pct is not None and range_pct >= 80)
    ):
        heat = _check("valuation_heat", "估值热度", "watch", heat_display, "估值不算便宜，先确认是不是大家都在追。")
    elif trailing_pe is not None and trailing_pe <= 0:
        heat = _check("valuation_heat", "估值热度", "watch", heat_display, "市盈率为负，估值热度要结合亏损一起看。")
    else:
        heat = _check("valuation_heat", "估值热度", "pass", heat_display, "估值热度目前不算拥挤。")

    checks = [profit, growth, debt, heat]
    scored = [item for item in checks if item["status"] != "na"]
    if any(item["status"] == "fail" for item in scored):
        overall = "fail"
    elif scored and all(item["status"] == "pass" for item in scored) and len(scored) == len(checks):
        overall = "pass"
    elif scored:
        overall = "watch"
    else:
        overall = "na"

    return {
        "overall": overall,
        "overall_label": STATUS_LABELS[overall],
        "checks": checks,
        "metrics": {
            "net_margin": net_margin,
            "revenue_growth": revenue_growth,
            "earnings_growth": earnings_growth,
            "debt_to_equity": debt_to_equity,
            "current_ratio": current_ratio,
            "trailing_pe": trailing_pe,
            "price_to_sales": price_to_sales,
            "price": price,
            "fifty_two_week_high": high_52,
            "fifty_two_week_low": low_52,
        },
        "source": metrics.get("source") or "Yahoo Finance",
    }


def metrics_from_yahoo_info(info: dict[str, Any] | None) -> dict[str, Any]:
    info = info or {}
    return {
        "net_margin": _ratio_to_percent(info.get("profitMargins")),
        "revenue_growth": _ratio_to_percent(info.get("revenueGrowth")),
        "earnings_growth": _ratio_to_percent(info.get("earningsGrowth")),
        "debt_to_equity": _debt_ratio(info.get("debtToEquity")),
        "current_ratio": _as_float(info.get("currentRatio")),
        "trailing_pe": _as_float(info.get("trailingPE")),
        "price_to_sales": _as_float(info.get("priceToSalesTrailing12Months")),
        "price": _as_float(info.get("currentPrice") or info.get("regularMarketPrice")),
        "fifty_two_week_high": _as_float(info.get("fiftyTwoWeekHigh")),
        "fifty_two_week_low": _as_float(info.get("fiftyTwoWeekLow")),
        "source": "Yahoo Finance",
    }


def metrics_from_enrichment(payload: dict[str, Any] | None) -> dict[str, Any]:
    payload = payload or {}
    fundamentals = payload.get("fundamentals") or {}
    info = fundamentals.get("info") or {}
    balance = fundamentals.get("balance_sheet") or {}
    quote = payload.get("quote") or {}
    debt = _as_float(balance.get("total_debt"))
    equity = _as_float(balance.get("stockholders_equity"))
    debt_to_equity = None
    if debt is not None and equity not in (None, 0):
        debt_to_equity = debt / equity
    return {
        "net_margin": None,
        "revenue_growth": None,
        "earnings_growth": None,
        "debt_to_equity": debt_to_equity,
        "current_ratio": None,
        "trailing_pe": _as_float(info.get("trailing_pe")),
        "price_to_sales": None,
        "price": _as_float(quote.get("price")),
        "fifty_two_week_high": None,
        "fifty_two_week_low": None,
        "source": "Yahoo Finance",
    }


def metrics_from_ratings(ratings: dict[str, Any] | None) -> dict[str, Any]:
    ratings = ratings or {}
    return {
        "trailing_pe": _as_float(ratings.get("pe_ratio")),
        "price_to_sales": _as_float(ratings.get("ps_ratio")),
        "fifty_two_week_high": _as_float(ratings.get("week52_high")),
        "fifty_two_week_low": _as_float(ratings.get("week52_low")),
        "source": "Yahoo Finance",
    }


def needs_live_metrics(metrics: dict[str, Any]) -> bool:
    return any(
        metrics.get(key) is None
        for key in ("net_margin", "revenue_growth", "debt_to_equity", "trailing_pe")
    )


TIMESERIES_TYPES = (
    "annualOperatingRevenue",
    "annualNetIncome",
    "trailingNetIncome",
    "annualTotalDebt",
    "annualStockholdersEquity",
    "annualCurrentAssets",
    "annualCurrentLiabilities",
    "annualPeRatio",
)
_METRICS_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
_METRICS_TTL_SECONDS = 300


def _series_values(payload: dict[str, Any], metric: str) -> list[tuple[str, float]]:
    rows: list[tuple[str, float]] = []
    for item in ((payload.get("timeseries") or {}).get("result") or []):
        types = ((item.get("meta") or {}).get("type") or [])
        if metric not in types:
            continue
        for row in item.get(metric) or []:
            if not row:
                continue
            value = _as_float(((row.get("reportedValue") or {}).get("raw")))
            as_of = row.get("asOfDate") or ""
            if value is not None:
                rows.append((as_of, value))
    rows.sort(key=lambda pair: pair[0])
    return rows


def _latest(rows: list[tuple[str, float]]) -> float | None:
    return rows[-1][1] if rows else None


def _yoy_growth(rows: list[tuple[str, float]]) -> float | None:
    if len(rows) < 2 or rows[-2][1] == 0:
        return None
    return round((rows[-1][1] / rows[-2][1] - 1) * 100, 4)


def metrics_from_timeseries(payload: dict[str, Any] | None) -> dict[str, Any]:
    payload = payload or {}
    revenue = _series_values(payload, "annualOperatingRevenue")
    net_income = _series_values(payload, "annualNetIncome")
    trailing_income = _series_values(payload, "trailingNetIncome")
    debt = _latest(_series_values(payload, "annualTotalDebt"))
    equity = _latest(_series_values(payload, "annualStockholdersEquity"))
    assets = _latest(_series_values(payload, "annualCurrentAssets"))
    liabilities = _latest(_series_values(payload, "annualCurrentLiabilities"))
    income = _latest(trailing_income) or _latest(net_income)
    sales = _latest(revenue)
    net_margin = None
    if income is not None and sales not in (None, 0):
        net_margin = round(income / sales * 100, 4)
    debt_to_equity = None
    if debt is not None and equity not in (None, 0):
        debt_to_equity = debt / equity
    current_ratio = None
    if assets is not None and liabilities not in (None, 0):
        current_ratio = assets / liabilities
    return {
        "net_margin": net_margin,
        "revenue_growth": _yoy_growth(revenue),
        "earnings_growth": _yoy_growth(net_income),
        "debt_to_equity": debt_to_equity,
        "current_ratio": current_ratio,
        "trailing_pe": _latest(_series_values(payload, "annualPeRatio")),
        "source": "Yahoo Finance",
    }


def metrics_from_chart(payload: dict[str, Any] | None) -> dict[str, Any]:
    result = (((payload or {}).get("chart") or {}).get("result") or [])
    meta = result[0].get("meta") if result else {}
    meta = meta or {}
    return {
        "price": _as_float(meta.get("regularMarketPrice")),
        "fifty_two_week_high": _as_float(meta.get("fiftyTwoWeekHigh")),
        "fifty_two_week_low": _as_float(meta.get("fiftyTwoWeekLow")),
        "source": "Yahoo Finance",
    }


def _fetch_yahoo_metrics_sync(ticker: str) -> dict[str, Any]:
    import yfinance as yf

    stock = yf.Ticker(ticker)
    try:
        info = stock.info or {}
    except Exception:
        info = {}
    return metrics_from_yahoo_info(info)


async def _fetch_yahoo_http_metrics(ticker: str) -> dict[str, Any]:
    from app.services.http import get_http_client

    client = get_http_client()
    symbol = quote(ticker, safe="")
    period2 = int(time.time()) + 86400
    period1 = period2 - 5 * 365 * 86400
    timeseries_url = (
        "https://query2.finance.yahoo.com/ws/fundamentals-timeseries/v1/finance/timeseries/"
        f"{symbol}?period1={period1}&period2={period2}&type={','.join(TIMESERIES_TYPES)}"
    )
    chart_url = (
        f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
        "?range=5d&interval=1d&includePrePost=false"
    )
    timeseries_payload: dict[str, Any] = {}
    chart_payload: dict[str, Any] = {}
    try:
        response = await client.get(timeseries_url)
        response.raise_for_status()
        timeseries_payload = response.json()
    except Exception as exc:
        logger.warning("Yahoo timeseries failed for %s (%s)", ticker, type(exc).__name__)
    try:
        response = await client.get(chart_url)
        response.raise_for_status()
        chart_payload = response.json()
    except Exception as exc:
        logger.warning("Yahoo chart metrics failed for %s (%s)", ticker, type(exc).__name__)
    return merge_metrics(metrics_from_timeseries(timeseries_payload), metrics_from_chart(chart_payload))


async def fetch_yahoo_metrics(ticker: str) -> dict[str, Any]:
    cached = _METRICS_CACHE.get(ticker)
    now = time.time()
    if cached and now - cached[0] < _METRICS_TTL_SECONDS:
        return cached[1]

    metrics = {"source": "Yahoo Finance"}
    try:
        metrics = await asyncio.wait_for(_fetch_yahoo_http_metrics(ticker), timeout=FETCH_TIMEOUT_SECONDS)
    except Exception as exc:
        logger.warning("Yahoo principle metrics failed for %s (%s)", ticker, type(exc).__name__)

    if needs_live_metrics(metrics):
        try:
            info_metrics = await asyncio.wait_for(
                asyncio.to_thread(_fetch_yahoo_metrics_sync, ticker),
                timeout=FETCH_TIMEOUT_SECONDS,
            )
            metrics = merge_metrics(metrics, info_metrics)
        except Exception as exc:
            logger.warning("Yahoo info metrics failed for %s (%s)", ticker, type(exc).__name__)

    _METRICS_CACHE[ticker] = (now, metrics)
    return metrics


def empty_review(ticker: str) -> dict[str, Any]:
    return {
        "ticker": ticker,
        "why_hold": "",
        "story_changed": False,
        "story_note": "",
        "status_before": "watch",
        "status_search": "watch",
        "status_fundamentals": "watch",
        "status_avoid": "watch",
        "status_hold": "watch",
        "checks": {item["id"]: False for item in CHECK_ITEMS},
        "updated_at": None,
    }
