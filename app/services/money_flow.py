"""
Money flow analysis: OBV trend, volume comparison, MFI.

Uses daily OHLCV data to assess fund flow direction.
"""
from __future__ import annotations


def calc_obv_series(closes: list[float], volumes: list[int]) -> list[int]:
    """Calculate On-Balance Volume series."""
    if len(closes) < 2:
        return []
    obv = [0]
    for i in range(1, len(closes)):
        if closes[i] > closes[i - 1]:
            obv.append(obv[-1] + volumes[i])
        elif closes[i] < closes[i - 1]:
            obv.append(obv[-1] - volumes[i])
        else:
            obv.append(obv[-1])
    return obv


def calc_mfi(highs: list[float], lows: list[float], closes: list[float],
             volumes: list[int], period: int = 14) -> float | None:
    """
    Calculate Money Flow Index (0-100).
    MFI is a volume-weighted RSI — combines price and volume.
    """
    n = len(closes)
    if n < period + 1:
        return None

    # Typical price
    typical = [(highs[i] + lows[i] + closes[i]) / 3 for i in range(n)]

    positive_flow = 0.0
    negative_flow = 0.0

    for i in range(n - period, n):
        money_flow = typical[i] * volumes[i]
        if typical[i] > typical[i - 1]:
            positive_flow += money_flow
        elif typical[i] < typical[i - 1]:
            negative_flow += money_flow

    if negative_flow == 0:
        return 100.0

    mfi = 100 - (100 / (1 + positive_flow / negative_flow))
    return round(mfi, 1)


def analyze_money_flow(prices: list[dict], days: int = 10) -> dict:
    """
    Analyze money flow for the most recent `days` trading days.

    Args:
        prices: List of dicts with open, high, low, close, volume (oldest first)
        days: Number of recent days to analyze (default 10)

    Returns dict with:
        - obv_trend: "流入" / "流出" / "持平"
        - obv_change_pct: percentage change in OBV
        - volume_ratio: recent 5d avg volume / 20d avg volume
        - volume_label: "放量" / "缩量" / "平量"
        - mfi: Money Flow Index (0-100)
        - mfi_signal: "超买" / "超卖" / "中性"
        - daily_flows: list of per-day flow data for charting
    """
    if len(prices) < 21:
        return {
            "obv_trend": "数据不足",
            "obv_change_pct": 0,
            "volume_ratio": 1.0,
            "volume_label": "平量",
            "mfi": None,
            "mfi_signal": "N/A",
            "daily_flows": [],
        }

    closes = [float(p["close"]) for p in prices]
    volumes = [int(p["volume"]) for p in prices]
    highs = [float(p["high"]) for p in prices]
    lows = [float(p["low"]) for p in prices]

    # OBV
    obv = calc_obv_series(closes, volumes)

    # OBV trend over last `days`
    if len(obv) >= days:
        obv_start = obv[-days]
        obv_end = obv[-1]
        obv_diff = obv_end - obv_start
        obv_pct = (obv_diff / abs(obv_start) * 100) if obv_start != 0 else 0

        if obv_pct > 5:
            obv_trend = "流入"
        elif obv_pct < -5:
            obv_trend = "流出"
        else:
            obv_trend = "持平"
    else:
        obv_trend = "持平"
        obv_pct = 0

    # Volume comparison
    recent_5d = volumes[-5:]
    all_20d = volumes[-20:]
    avg_5 = sum(recent_5d) / 5
    avg_20 = sum(all_20d) / 20

    vol_ratio = avg_5 / avg_20 if avg_20 > 0 else 1.0
    if vol_ratio >= 1.5:
        vol_label = "放量"
    elif vol_ratio <= 0.7:
        vol_label = "缩量"
    else:
        vol_label = "平量"

    # MFI
    mfi = calc_mfi(highs, lows, closes, volumes)
    if mfi is not None:
        if mfi >= 80:
            mfi_signal = "超买"
        elif mfi <= 20:
            mfi_signal = "超卖"
        else:
            mfi_signal = "中性"
    else:
        mfi_signal = "N/A"

    # Per-day flow data for charting (last 10 days)
    daily_flows = []
    recent_prices = prices[-days:] if len(prices) >= days else prices
    for i, p in enumerate(recent_prices):
        close = float(p["close"])
        volume = int(p["volume"])
        prev_close = float(recent_prices[i - 1]["close"]) if i > 0 else close

        if close > prev_close:
            flow_type = "in"
        elif close < prev_close:
            flow_type = "out"
        else:
            flow_type = "neutral"

        daily_flows.append({
            "date": p.get("trade_date", ""),
            "volume": volume,
            "close": close,
            "change_pct": round((close / prev_close - 1) * 100, 2) if prev_close != 0 else 0,
            "flow_type": flow_type,
        })

    return {
        "obv_trend": obv_trend,
        "obv_change_pct": round(obv_pct, 1),
        "volume_ratio": round(vol_ratio, 2),
        "volume_label": vol_label,
        "mfi": mfi,
        "mfi_signal": mfi_signal,
        "daily_flows": daily_flows,
    }
