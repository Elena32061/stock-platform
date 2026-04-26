from __future__ import annotations
"""
Analysis engine for stock technical indicators and commentary generation.

Works with lists of price dicts, each containing:
    trade_date, open, high, low, close, volume
"""

import numpy as np


# ---------------------------------------------------------------------------
# Technical Indicators
# ---------------------------------------------------------------------------

def calc_ma(closes: list[float], period: int) -> list[float | None]:
    """Simple Moving Average. Returns None for positions with insufficient data."""
    result: list[float | None] = []
    for i in range(len(closes)):
        if i + 1 < period:
            result.append(None)
        else:
            window = closes[i + 1 - period: i + 1]
            result.append(float(np.mean(window)))
    return result


def calc_rsi(closes: list[float], period: int = 14) -> list[float | None]:
    """
    Relative Strength Index using Wilder's smoothing method.
    Returns None for positions with insufficient data.
    """
    if len(closes) < 2:
        return [None] * len(closes)

    result: list[float | None] = [None] * len(closes)
    closes_arr = np.array(closes, dtype=float)
    deltas = np.diff(closes_arr)

    gains = np.where(deltas > 0, deltas, 0.0)
    losses = np.where(deltas < 0, -deltas, 0.0)

    if len(deltas) < period:
        return result

    # Seed with simple average over first period
    avg_gain = float(np.mean(gains[:period]))
    avg_loss = float(np.mean(losses[:period]))

    def _rsi_from_avg(ag: float, al: float) -> float:
        if al == 0:
            return 100.0
        rs = ag / al
        return 100.0 - (100.0 / (1.0 + rs))

    result[period] = _rsi_from_avg(avg_gain, avg_loss)

    # Wilder smoothing for subsequent values
    for i in range(period, len(deltas)):
        avg_gain = (avg_gain * (period - 1) + gains[i]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i]) / period
        result[i + 1] = _rsi_from_avg(avg_gain, avg_loss)

    return result


def calc_macd(closes: list[float]) -> dict:
    """
    MACD using 12/26/9 EMA periods.
    Returns dict with keys macd, signal, histogram — each a list[float | None].
    """
    n = len(closes)
    empty: list[float | None] = [None] * n

    if n == 0:
        return {"macd": empty, "signal": empty, "histogram": empty}

    closes_arr = np.array(closes, dtype=float)

    def _ema(arr: np.ndarray, span: int) -> list[float | None]:
        if len(arr) < span:
            return [None] * len(arr)
        k = 2.0 / (span + 1)
        out: list[float | None] = [None] * len(arr)
        seed_idx = span - 1
        out[seed_idx] = float(np.mean(arr[:span]))
        for i in range(seed_idx + 1, len(arr)):
            out[i] = arr[i] * k + out[i - 1] * (1 - k)  # type: ignore[operator]
        return out

    ema12 = _ema(closes_arr, 12)
    ema26 = _ema(closes_arr, 26)

    macd_line: list[float | None] = []
    for e12, e26 in zip(ema12, ema26):
        if e12 is None or e26 is None:
            macd_line.append(None)
        else:
            macd_line.append(e12 - e26)

    first_valid = next((i for i, v in enumerate(macd_line) if v is not None), None)
    signal_line: list[float | None] = [None] * n
    histogram: list[float | None] = [None] * n

    if first_valid is not None:
        dense = [v for v in macd_line[first_valid:] if v is not None]
        dense_arr = np.array(dense, dtype=float)
        dense_signal = _ema(dense_arr, 9)

        for j, sig in enumerate(dense_signal):
            idx = first_valid + j
            if sig is not None and macd_line[idx] is not None:
                signal_line[idx] = sig
                histogram[idx] = macd_line[idx] - sig  # type: ignore[operator]

    return {"macd": macd_line, "signal": signal_line, "histogram": histogram}


# ---------------------------------------------------------------------------
# Pattern Detection
# ---------------------------------------------------------------------------

def detect_streak(prices: list[dict]) -> dict:
    """
    Detect consecutive up/down closes.
    Returns {"direction": "up"|"down"|"flat", "days": int}.
    """
    if len(prices) < 2:
        return {"direction": "flat", "days": 0}

    closes = [float(p["close"]) for p in prices]

    last_change = closes[-1] - closes[-2]
    if last_change > 0:
        direction = "up"
    elif last_change < 0:
        direction = "down"
    else:
        direction = "flat"

    days = 1
    for i in range(len(closes) - 2, 0, -1):
        change = closes[i] - closes[i - 1]
        if direction == "up" and change > 0:
            days += 1
        elif direction == "down" and change < 0:
            days += 1
        elif direction == "flat" and change == 0:
            days += 1
        else:
            break

    return {"direction": direction, "days": days}


def detect_volume_trend(prices: list[dict], days: int = 5) -> str:
    """
    Compare recent `days` average volume to overall average.
    Returns "放量" / "缩量" / "平量".
    """
    if len(prices) < days + 1:
        return "平量"

    volumes = [float(p["volume"]) for p in prices]
    recent_avg = float(np.mean(volumes[-days:]))
    overall_avg = float(np.mean(volumes[:-days]))

    if overall_avg == 0:
        return "平量"

    ratio = recent_avg / overall_avg
    if ratio >= 1.5:
        return "放量"
    elif ratio <= 0.7:
        return "缩量"
    else:
        return "平量"


def detect_ma_crossover(closes: list[float]) -> list[str]:
    """
    Detect if the latest close crossed above or below MA5 / MA20 / MA60.
    Returns a list of signal strings, e.g. ["突破MA20", "跌破MA60"].
    """
    if len(closes) < 2:
        return []

    signals: list[str] = []
    current = closes[-1]
    previous = closes[-2]

    for period, label in ((5, "MA5"), (20, "MA20"), (60, "MA60")):
        ma_values = calc_ma(closes, period)
        if len(ma_values) < 2:
            continue
        ma_now = ma_values[-1]
        ma_prev = ma_values[-2]
        if ma_now is None or ma_prev is None:
            continue

        if previous <= ma_prev and current > ma_now:
            signals.append(f"突破{label}")
        elif previous >= ma_prev and current < ma_now:
            signals.append(f"跌破{label}")

    return signals


# ---------------------------------------------------------------------------
# Comment Generation
# ---------------------------------------------------------------------------

def _build_comment(summary_data: dict) -> str:
    """Generate a 1-2 sentence Chinese market comment from summary data."""
    parts: list[str] = []

    streak = summary_data.get("streak", {})
    direction = streak.get("direction", "flat")
    days = streak.get("days", 0)
    daily_change = summary_data.get("daily_change", 0.0)
    weekly_change = summary_data.get("weekly_change", 0.0)
    volume_trend = summary_data.get("volume_trend", "平量")
    ma_signals = summary_data.get("ma_signals", [])
    rsi = summary_data.get("rsi")
    macd_data = summary_data.get("macd", {})
    histogram = macd_data.get("histogram")

    if days >= 2:
        if direction == "up":
            parts.append(f"连涨{days}天，累计涨幅{weekly_change:.1f}%")
        elif direction == "down":
            parts.append(f"连跌{days}天，累计跌幅{abs(weekly_change):.1f}%")
    elif abs(daily_change) >= 3:
        if daily_change > 0:
            parts.append(f"今日大涨{daily_change:.1f}%")
        else:
            parts.append(f"今日大跌{abs(daily_change):.1f}%")

    if ma_signals:
        parts.append("、".join(ma_signals))

    if volume_trend == "放量" and direction == "up":
        parts.append("放量上攻，上涨动能较强")
    elif volume_trend == "放量" and direction == "down":
        parts.append("放量下跌，卖压较重")
    elif volume_trend == "缩量" and direction == "up":
        parts.append("成交量逐步缩小，短期注意获利回吐风险")
    elif volume_trend == "缩量" and direction == "flat":
        parts.append(f"缩量横盘第{days}天，等待方向选择")
    elif volume_trend == "缩量":
        parts.append("缩量整理")

    if rsi is not None:
        if rsi < 30:
            parts.append(f"RSI进入超卖区间({rsi:.1f})，可能迎来反弹")
        elif rsi > 70:
            parts.append(f"RSI进入超买区间({rsi:.1f})，注意回调风险")

    if histogram is not None:
        if histogram > 0:
            parts.append("MACD金叉向上，趋势偏多")
        elif histogram < 0:
            parts.append("MACD死叉向下，趋势偏空")

    if not parts:
        change_word = "上涨" if daily_change >= 0 else "下跌"
        parts.append(f"今日{change_word}{abs(daily_change):.2f}%，市场观望情绪较浓")

    sentence = "，".join(parts) + "。"
    return sentence


# ---------------------------------------------------------------------------
# Bollinger Bands & Trend Alignment
# ---------------------------------------------------------------------------

def calc_bollinger(closes: list[float], period: int = 20, num_std: float = 2.0) -> dict:
    """
    Bollinger Bands: MA20 ± 2σ.
    Returns upper, middle, lower band values and position (0-100%).
    """
    if len(closes) < period:
        return {"upper": None, "middle": None, "lower": None, "position": None}

    window = closes[-period:]
    middle = float(np.mean(window))
    std = float(np.std(window, ddof=1))
    upper = middle + num_std * std
    lower = middle - num_std * std

    current = closes[-1]
    band_width = upper - lower
    position = round((current - lower) / band_width * 100, 1) if band_width > 0 else 50.0

    return {
        "upper": round(upper, 2),
        "middle": round(middle, 2),
        "lower": round(lower, 2),
        "position": position,
        "signal": "上轨附近" if position > 80 else "下轨附近" if position < 20 else "中轨区间",
    }


def detect_trend_alignment(ma5, ma20, ma60, ma200=None) -> dict:
    """
    Detect MA alignment pattern.
    多头排列: MA5 > MA20 > MA60 (bullish)
    空头排列: MA5 < MA20 < MA60 (bearish)
    """
    values = [v for v in [ma5, ma20, ma60] if v is not None]
    if len(values) < 3:
        return {"pattern": "数据不足", "signal": "neutral"}

    if ma5 > ma20 > ma60:
        pattern = "多头排列"
        signal = "bullish"
    elif ma5 < ma20 < ma60:
        pattern = "空头排列"
        signal = "bearish"
    elif ma5 > ma20 and ma20 < ma60:
        pattern = "底部交叉"
        signal = "turning_bull"
    elif ma5 < ma20 and ma20 > ma60:
        pattern = "顶部交叉"
        signal = "turning_bear"
    else:
        pattern = "震荡整理"
        signal = "neutral"

    desc = {
        "bullish": "短中长期均线多头排列，趋势向上",
        "bearish": "短中长期均线空头排列，趋势向下",
        "turning_bull": "短期均线向上穿越，可能形成底部反转",
        "turning_bear": "短期均线向下穿越，注意趋势转弱",
        "neutral": "均线交织，无明确趋势方向",
    }

    return {"pattern": pattern, "signal": signal, "description": desc[signal]}


# ---------------------------------------------------------------------------
# Main Entry Point
# ---------------------------------------------------------------------------

def generate_summary(prices: list[dict], ticker: str) -> dict:
    """
    Generate a full analysis summary for a stock.

    Args:
        prices: List of price dicts with keys trade_date, open, high, low, close, volume.
                Should be ordered oldest-first.
        ticker: Stock ticker symbol (used for context, not calculation).

    Returns:
        Dict with current_price, daily_change, weekly_change, streak, volume_trend,
        ma_signals, ma5, ma20, ma60, rsi, macd, comment.
    """
    if not prices:
        return {
            "current_price": None,
            "daily_change": 0.0,
            "weekly_change": 0.0,
            "streak": {"direction": "flat", "days": 0},
            "volume_trend": "平量",
            "ma_signals": [],
            "ma5": None,
            "ma20": None,
            "ma60": None,
            "rsi": None,
            "macd": {"macd": None, "signal": None, "histogram": None},
            "comment": "暂无数据。",
        }

    closes = [float(p["close"]) for p in prices]
    current_price = closes[-1]

    if len(closes) >= 2:
        daily_change = (closes[-1] - closes[-2]) / closes[-2] * 100
    else:
        daily_change = 0.0

    if len(closes) >= 6:
        weekly_change = (closes[-1] - closes[-6]) / closes[-6] * 100
    elif len(closes) >= 2:
        weekly_change = (closes[-1] - closes[0]) / closes[0] * 100
    else:
        weekly_change = 0.0

    streak = detect_streak(prices)
    volume_trend = detect_volume_trend(prices)

    def _latest(values: list[float | None]) -> float | None:
        for v in reversed(values):
            if v is not None:
                return v
        return None

    ma5_vals = calc_ma(closes, 5)
    ma20_vals = calc_ma(closes, 20)
    ma60_vals = calc_ma(closes, 60)
    ma200_vals = calc_ma(closes, 200)
    ma5 = _latest(ma5_vals)
    ma20 = _latest(ma20_vals)
    ma60 = _latest(ma60_vals)
    ma200 = _latest(ma200_vals)

    ma_signals = detect_ma_crossover(closes)

    rsi_vals = calc_rsi(closes)
    rsi = _latest(rsi_vals)

    macd_result = calc_macd(closes)
    macd_latest = float(macd_result["macd"][-1]) if macd_result["macd"][-1] is not None else None
    signal_latest = float(macd_result["signal"][-1]) if macd_result["signal"][-1] is not None else None
    histogram_latest = float(macd_result["histogram"][-1]) if macd_result["histogram"][-1] is not None else None

    summary: dict = {
        "current_price": current_price,
        "daily_change": round(daily_change, 2),
        "weekly_change": round(weekly_change, 2),
        "streak": streak,
        "volume_trend": volume_trend,
        "ma_signals": ma_signals,
        "ma5": round(ma5, 4) if ma5 is not None else None,
        "ma20": round(ma20, 4) if ma20 is not None else None,
        "ma60": round(ma60, 4) if ma60 is not None else None,
        "ma200": round(ma200, 4) if ma200 is not None else None,
        "rsi": round(rsi, 2) if rsi is not None else None,
        "macd": {
            "macd": round(macd_latest, 4) if macd_latest is not None else None,
            "signal": round(signal_latest, 4) if signal_latest is not None else None,
            "histogram": round(histogram_latest, 4) if histogram_latest is not None else None,
        },
        "comment": "",
    }

    summary["comment"] = _build_comment(summary)
    summary["support_resistance"] = calc_support_resistance(prices, ma5, ma20, ma60)
    summary["scenarios"] = build_scenarios(summary)
    summary["advice"] = build_advice(summary)
    summary["bollinger"] = calc_bollinger(closes)
    summary["trend_alignment"] = detect_trend_alignment(ma5, ma20, ma60, ma200)

    return summary


# ---------------------------------------------------------------------------
# Support / Resistance
# ---------------------------------------------------------------------------

def calc_support_resistance(prices, ma5, ma20, ma60):
    """Calculate support and resistance levels from recent price action and MAs."""
    if len(prices) < 5:
        return {"support": [], "resistance": []}

    recent = prices[-20:] if len(prices) >= 20 else prices
    current = float(prices[-1]["close"])
    highs = [float(p["high"]) for p in recent]
    lows = [float(p["low"]) for p in recent]

    resistance = []
    support = []

    recent_high = max(highs)
    if recent_high > current * 1.01:
        resistance.append({"level": round(recent_high, 2), "label": "近期高点"})

    recent_low = min(lows)
    if recent_low < current * 0.99:
        support.append({"level": round(recent_low, 2), "label": "近期低点"})

    for val, label in [(ma5, "MA5"), (ma20, "MA20"), (ma60, "MA60")]:
        if val is None:
            continue
        if val > current * 1.01:
            resistance.append({"level": round(val, 2), "label": label})
        elif val < current * 0.99:
            support.append({"level": round(val, 2), "label": label})

    resistance.sort(key=lambda x: x["level"])
    support.sort(key=lambda x: x["level"], reverse=True)

    return {"support": support[:3], "resistance": resistance[:3]}


# ---------------------------------------------------------------------------
# Scenario Prediction
# ---------------------------------------------------------------------------

def build_scenarios(summary):
    """Generate bullish / neutral / bearish scenarios with probabilities."""
    streak = summary.get("streak", {})
    direction = streak.get("direction", "flat")
    days = streak.get("days", 0)
    rsi = summary.get("rsi")
    volume = summary.get("volume_trend", "平量")
    weekly = summary.get("weekly_change", 0)
    macd = summary.get("macd", {})
    histogram = macd.get("histogram")
    ma_signals = summary.get("ma_signals", [])
    price = summary.get("current_price", 0)
    sr = summary.get("support_resistance", {})

    bull, neutral, bear = 33, 34, 33

    if direction == "up" and days >= 3:
        bull += 10
        bear -= 5
        if volume == "缩量":
            bull -= 5
            neutral += 5
        if rsi and rsi > 70:
            bull -= 10
            bear += 10
    elif direction == "down" and days >= 3:
        bear += 10
        bull -= 5
        if rsi and rsi < 30:
            bear -= 10
            bull += 10

    if histogram and histogram > 0:
        bull += 5
        bear -= 5
    elif histogram and histogram < 0:
        bear += 5
        bull -= 5

    has_breakout = any("突破" in s for s in ma_signals)
    has_breakdown = any("跌破" in s for s in ma_signals)
    if has_breakout:
        bull += 5
    if has_breakdown:
        bear += 5

    if weekly > 30:
        neutral += 10
        bull -= 5
    elif weekly < -20:
        neutral += 5
        bull += 5

    total = bull + neutral + bear
    bull = round(bull / total * 100)
    neutral = round(neutral / total * 100)
    bear = 100 - bull - neutral

    supports = sr.get("support", [])
    resistances = sr.get("resistance", [])
    sup_str = f"${supports[0]['level']}" if supports else f"${price * 0.9:.2f}"
    res_str = f"${resistances[0]['level']}" if resistances else f"${price * 1.1:.2f}"

    scenarios = [
        {
            "name": "乐观",
            "probability": bull,
            "css_class": "bull",
            "description": _bull_desc(summary, res_str),
            "target": res_str,
        },
        {
            "name": "中性",
            "probability": neutral,
            "css_class": "neutral",
            "description": _neutral_desc(summary, sup_str, res_str),
            "range": f"{sup_str}–{res_str}",
        },
        {
            "name": "悲观",
            "probability": bear,
            "css_class": "bear",
            "description": _bear_desc(summary, sup_str),
            "target": sup_str,
        },
    ]
    return scenarios


def _bull_desc(s, resistance):
    streak = s.get("streak", {})
    if streak.get("direction") == "up" and streak.get("days", 0) >= 3:
        return f"多头强势延续，若放量突破{resistance}可进一步上探。关注成交量配合情况。"
    return f"技术面偏多，上方目标看{resistance}。需放量确认突破有效性。"


def _neutral_desc(s, support, resistance):
    return f"大概率在{support}至{resistance}区间震荡整理，消化前期涨幅/跌幅，等待新的催化剂。"


def _bear_desc(s, support):
    rsi = s.get("rsi")
    if rsi and rsi > 70:
        return f"RSI超买，获利盘压力大，回调风险较高。下方关注{support}支撑。"
    return f"若跌破关键支撑，可能继续下探至{support}附近。注意控制风险。"


# ---------------------------------------------------------------------------
# Trading Advice
# ---------------------------------------------------------------------------

def build_advice(summary):
    """Generate trading advice based on analysis."""
    streak = summary.get("streak", {})
    direction = streak.get("direction", "flat")
    days = streak.get("days", 0)
    rsi = summary.get("rsi")
    weekly = summary.get("weekly_change", 0)
    volume = summary.get("volume_trend", "平量")
    sr = summary.get("support_resistance", {})
    supports = sr.get("support", [])

    sup_str = f"${supports[0]['level']}" if supports else "下方支撑位"

    advice = []

    if direction == "up" and weekly > 20:
        advice.append({
            "type": "已持仓",
            "action": "部分止盈",
            "detail": f"累计涨幅{weekly:.1f}%，建议减仓锁定利润，保留底仓观察后续走势。",
        })
    elif direction == "down" and days >= 3:
        advice.append({
            "type": "已持仓",
            "action": "谨慎持有",
            "detail": f"连跌{days}天，若跌破{sup_str}考虑止损。反弹可适当减仓。",
        })
    else:
        advice.append({
            "type": "已持仓",
            "action": "继续持有",
            "detail": "走势平稳，暂无明显卖出信号，关注成交量变化。",
        })

    if rsi and rsi > 70 and weekly > 15:
        advice.append({
            "type": "空仓",
            "action": "暂不追高",
            "detail": f"RSI超买({rsi:.0f})，短期涨幅过大，等回调至{sup_str}附近再考虑。",
        })
    elif rsi and rsi < 30:
        advice.append({
            "type": "空仓",
            "action": "可以关注",
            "detail": f"RSI超卖({rsi:.0f})，可能迎来反弹，可小仓位试探性建仓。",
        })
    elif direction == "up" and volume == "放量" and days <= 2:
        advice.append({
            "type": "空仓",
            "action": "可以介入",
            "detail": "放量上攻初期，趋势向好，可适量建仓并设好止损。",
        })
    else:
        advice.append({
            "type": "空仓",
            "action": "观望等待",
            "detail": f"等待明确信号，关注{sup_str}支撑和成交量变化。",
        })

    advice.append({
        "type": "关注要点",
        "action": "近期催化剂",
        "detail": "关注财报发布、重大合同、行业政策等事件对股价的影响。",
    })

    return advice
