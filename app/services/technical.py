"""
Technical Analysis Engine.

Answers 4 questions for any stock:
1. What is the current trend?
2. What is the current structure?
3. Is the move confirmed by volume?
4. Where are the risk boundaries?

This module handles timing, not fundamental quality.
"""
from __future__ import annotations
from typing import Optional
from app.services.ta_config import (
    WEIGHTS, MA_SHORT, MA_MID, MA_LONG,
    VOLUME_AVG_PERIOD, VOLUME_HIGH_RATIO, VOLUME_LOW_RATIO,
    HIGH_52W_NEAR_PCT, BREAKOUT_LOOKBACK,
    ACTION_STRONG, ACTION_MODERATE, ACTION_WEAK, ACTION_MATRIX,
)


def _sma(values: list[float], period: int) -> Optional[float]:
    """Simple moving average of last `period` values."""
    if len(values) < period:
        return None
    return sum(values[-period:]) / period


def _clamp(v: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, v))


# ═══════════════════════════════════════════════════════════
# 1. Trend Analysis (35%)
# ═══════════════════════════════════════════════════════════

def analyze_trend(price: float, ma20: Optional[float], ma50: Optional[float], ma200: Optional[float]) -> dict:
    """
    Determine trend status from price vs MA alignment.

    Strong uptrend: price > MA20 > MA50 > MA200
    Uptrend pullback: price < MA20 but MA50 > MA200
    Sideways: price oscillating around MA50
    Downtrend: price < MA50 < MA200
    """
    if ma50 is None:
        return {"status": "sideways", "score": 50, "summary": "趋势分析数据不足。"}

    has_ma200 = ma200 is not None
    has_ma20 = ma20 is not None

    # Full alignment check
    if has_ma20 and has_ma200 and price > ma20 > ma50 > ma200:
        return {
            "status": "uptrend",
            "score": 95,
            "summary": "强上升趋势：价格位于所有关键均线上方，MA20>MA50>MA200多头排列。",
        }

    if has_ma20 and has_ma200 and price > ma50 and ma50 > ma200 and price < ma20:
        return {
            "status": "uptrend",
            "score": 70,
            "summary": "中期上升趋势完好（MA50>MA200），但短期回调至MA20下方，可能是逢低买入区域。",
        }

    if has_ma200 and price > ma50 and ma50 > ma200:
        return {
            "status": "uptrend",
            "score": 75,
            "summary": "价格位于MA50上方且MA50高于MA200，上升趋势健康。",
        }

    if has_ma200 and price < ma50 < ma200:
        return {
            "status": "downtrend",
            "score": 10,
            "summary": "价格低于MA50和MA200，空头排列，下降趋势延续。",
        }

    if has_ma200 and price < ma200 and price > ma50:
        return {
            "status": "sideways",
            "score": 35,
            "summary": "价格位于MA50上方但低于MA200，正在尝试修复，但中期趋势仍偏弱。",
        }

    if has_ma200 and price < ma50 and ma50 > ma200:
        return {
            "status": "sideways",
            "score": 40,
            "summary": "价格跌破MA50，但MA50仍高于MA200，关注趋势是否进一步恶化。",
        }

    # Fallback: use price vs MA50 only
    if price > ma50:
        pct_above = (price / ma50 - 1) * 100
        score = _clamp(55 + pct_above * 2, 50, 85)
        return {"status": "uptrend", "score": score, "summary": f"价格高于MA50约{pct_above:.1f}%，趋势偏多。"}
    else:
        pct_below = (1 - price / ma50) * 100
        score = _clamp(45 - pct_below * 2, 10, 45)
        return {"status": "downtrend", "score": score, "summary": f"价格低于MA50约{pct_below:.1f}%，趋势偏空。"}


# ═══════════════════════════════════════════════════════════
# 2. Structure Analysis (25%)
# ═══════════════════════════════════════════════════════════

def analyze_structure(
    closes: list[float],
    high_52w: float,
    low_52w: float,
) -> dict:
    """
    Identify structural pattern: breakout, pullback, range, or breakdown.
    """
    if len(closes) < BREAKOUT_LOOKBACK + 1:
        return {"status": "range", "score": 50, "summary": "结构分析数据不足。"}

    price = closes[-1]
    lookback = closes[-BREAKOUT_LOOKBACK - 1:-1]  # previous N days (excluding today)
    lookback_high = max(lookback)
    lookback_low = min(lookback)

    dist_from_52h = (high_52w - price) / high_52w * 100 if high_52w > 0 else 0
    dist_from_52l = (price - low_52w) / low_52w * 100 if low_52w > 0 else 0

    # Breakout: price exceeds recent range high AND near 52w high
    if price > lookback_high and dist_from_52h < HIGH_52W_NEAR_PCT:
        return {
            "status": "breakout",
            "score": 90,
            "summary": f"突破{BREAKOUT_LOOKBACK}日区间高点，距52周高点仅{dist_from_52h:.1f}%，结构强势。",
        }

    # Breakout from range (not near 52w high)
    if price > lookback_high:
        return {
            "status": "breakout",
            "score": 75,
            "summary": f"突破{BREAKOUT_LOOKBACK}日区间，距52周高点仍有{dist_from_52h:.1f}%。",
        }

    # Breakdown: price below recent range low
    if price < lookback_low:
        return {
            "status": "breakdown",
            "score": 10,
            "summary": f"跌破{BREAKOUT_LOOKBACK}日区间低点，结构恶化。",
        }

    # Pullback: price dropped from recent high but still above range low
    range_pct = (lookback_high - lookback_low) / lookback_high * 100 if lookback_high > 0 else 0
    price_position = (price - lookback_low) / (lookback_high - lookback_low) * 100 if lookback_high != lookback_low else 50

    if price_position < 30:
        return {
            "status": "pullback",
            "score": 35,
            "summary": f"向{BREAKOUT_LOOKBACK}日区间低端回调（位置{price_position:.0f}%），测试支撑。",
        }

    if price_position > 70:
        return {
            "status": "range",
            "score": 65,
            "summary": f"在{BREAKOUT_LOOKBACK}日区间上部震荡（位置{price_position:.0f}%），于高位附近整理。",
        }

    return {
        "status": "range",
        "score": 50,
        "summary": f"在{BREAKOUT_LOOKBACK}日区间内震荡（区间幅度{range_pct:.1f}%），无明确突破或跌破。",
    }


# ═══════════════════════════════════════════════════════════
# 3. Volume Confirmation (20%)
# ═══════════════════════════════════════════════════════════

def analyze_volume(
    closes: list[float],
    volumes: list[int],
) -> dict:
    """
    Check if recent price action is confirmed by volume.
    """
    if len(closes) < 2 or len(volumes) < VOLUME_AVG_PERIOD + 1:
        return {"status": "neutral", "score": 50, "volume_ratio": None,
                "summary": "成交量数据不足。"}

    today_vol = volumes[-1]
    avg_vol = sum(volumes[-VOLUME_AVG_PERIOD - 1:-1]) / VOLUME_AVG_PERIOD
    volume_ratio = today_vol / avg_vol if avg_vol > 0 else 1.0

    price_change = closes[-1] / closes[-2] - 1
    is_up = price_change > 0.001
    is_down = price_change < -0.001
    high_vol = volume_ratio >= VOLUME_HIGH_RATIO

    if is_up and high_vol:
        return {
            "status": "confirmed",
            "score": 90,
            "volume_ratio": round(volume_ratio, 2),
            "summary": f"今日涨幅获得放量确认（{volume_ratio:.1f}x），买盘压力真实。",
        }

    if is_down and high_vol:
        return {
            "status": "divergent",
            "score": 15,
            "volume_ratio": round(volume_ratio, 2),
            "summary": f"今日下跌伴随放量（{volume_ratio:.1f}x），卖盘压力真实，风险上升。",
        }

    if is_up and volume_ratio <= VOLUME_LOW_RATIO:
        return {
            "status": "neutral",
            "score": 45,
            "volume_ratio": round(volume_ratio, 2),
            "summary": f"价格上涨但成交量偏低（{volume_ratio:.1f}x），涨势可能缺乏信心。",
        }

    if is_down and volume_ratio <= VOLUME_LOW_RATIO:
        return {
            "status": "neutral",
            "score": 55,
            "volume_ratio": round(volume_ratio, 2),
            "summary": f"价格小幅下跌但成交量偏低（{volume_ratio:.1f}x），可能是噪音而非趋势转变。",
        }

    return {
        "status": "neutral",
        "score": 50,
        "volume_ratio": round(volume_ratio, 2),
        "summary": f"成交量接近均值（{volume_ratio:.1f}x），无明显确认或背离信号。",
    }


# ═══════════════════════════════════════════════════════════
# 4. Risk Level (20%)
# ═══════════════════════════════════════════════════════════

def analyze_risk(
    price: float,
    closes: list[float],
    ma50: Optional[float],
    ma200: Optional[float],
    high_52w: float,
    low_52w: float,
) -> dict:
    """
    Identify support, resistance, and stop zone.
    """
    # Find recent support: lowest low in last 20 days
    recent = closes[-20:] if len(closes) >= 20 else closes
    support = min(recent)
    resistance = max(recent)

    # Use MA levels as dynamic S/R
    dynamic_support = None
    if ma50 and ma50 < price:
        dynamic_support = ma50
    elif ma200 and ma200 < price:
        dynamic_support = ma200

    best_support = dynamic_support if dynamic_support and dynamic_support > support else support
    if best_support >= price * 0.99:
        best_support = support  # don't show support above current price

    # Stop zone description
    stop_parts = []
    if ma50 and price > ma50:
        stop_parts.append(f"MA50 (${ma50:.2f})")
    if support < price * 0.95:
        stop_parts.append(f"recent low (${support:.2f})")

    if stop_parts:
        stop_zone = f"关注是否跌破{' 或 '.join(stop_parts)}。"
    else:
        stop_zone = f"无明确止损位，52周低点为${low_52w:.2f}。"

    # Score: closer to support = riskier, closer to resistance = healthier (in uptrend)
    range_size = resistance - support
    if range_size > 0:
        position = (price - support) / range_size
        score = _clamp(position * 80 + 10, 10, 90)
    else:
        score = 50

    # Penalize if very close to 52w low
    dist_from_low = (price - low_52w) / low_52w * 100 if low_52w > 0 else 100
    if dist_from_low < 10:
        score = _clamp(score - 20, 5, score)

    summary_parts = []
    summary_parts.append(f"支撑位约${best_support:.2f}，阻力位约${resistance:.2f}。")
    if dist_from_low < 10:
        summary_parts.append(f"距52周低点仅{dist_from_low:.1f}%——风险偏高。")
    dist_from_high = (high_52w - price) / high_52w * 100 if high_52w > 0 else 0
    if dist_from_high < 5:
        summary_parts.append(f"距52周高点仅{dist_from_high:.1f}%。")

    return {
        "score": round(score),
        "supportLevel": round(best_support, 2),
        "resistanceLevel": round(resistance, 2),
        "stopZone": stop_zone,
        "summary": " ".join(summary_parts),
    }


# ═══════════════════════════════════════════════════════════
# Action Mapping
# ═══════════════════════════════════════════════════════════

def _tech_bucket(score: float) -> str:
    if score >= ACTION_STRONG:
        return "strong"
    elif score >= ACTION_MODERATE:
        return "moderate"
    elif score >= ACTION_WEAK:
        return "weak"
    return "very_weak"


def _map_actions(score: float) -> dict:
    bucket = _tech_bucket(score)
    return {
        regime: ACTION_MATRIX.get((bucket, regime), "hold")
        for regime in ("offensive", "balanced", "defensive")
    }


# ═══════════════════════════════════════════════════════════
# Main Entry Point
# ═══════════════════════════════════════════════════════════

def analyze_technicals(
    ticker: str,
    closes: list[float],
    volumes: list[int],
    highs: Optional[list[float]] = None,
    lows: Optional[list[float]] = None,
) -> dict:
    """
    Run full technical analysis on a stock.

    Args:
        ticker: Stock symbol
        closes: Daily close prices, oldest first
        volumes: Daily volumes, oldest first
        highs: Daily highs (optional, for 52w calc)
        lows: Daily lows (optional, for 52w calc)

    Returns structured technical analysis result.
    """
    if len(closes) < 5:
        return {
            "ticker": ticker,
            "technicalScore": 50,
            "trend": {"status": "sideways", "summary": "数据不足。"},
            "structure": {"status": "range", "summary": "数据不足。"},
            "volumeConfirmation": {"status": "neutral", "summary": "数据不足。"},
            "riskLevel": {"stopZone": "N/A", "supportLevel": None, "resistanceLevel": None, "summary": "数据不足。"},
            "indicators": {"price": closes[-1] if closes else 0, "ma20": None, "ma50": None, "ma200": None, "volumeRatio": None, "high52wDistancePct": None, "low52wDistancePct": None},
            "actionByRegime": {"offensive": "hold", "balanced": "hold", "defensive": "hold"},
            "finalSummary": "价格数据不足，无法进行技术分析。",
        }

    price = closes[-1]
    ma20 = _sma(closes, MA_SHORT)
    ma50 = _sma(closes, MA_MID)
    ma200 = _sma(closes, MA_LONG)

    # 52-week high/low
    year_closes = closes[-252:] if len(closes) >= 252 else closes
    if highs:
        year_highs = highs[-252:] if len(highs) >= 252 else highs
        high_52w = max(year_highs)
    else:
        high_52w = max(year_closes)

    if lows:
        year_lows = lows[-252:] if len(lows) >= 252 else lows
        low_52w = min(year_lows)
    else:
        low_52w = min(year_closes)

    # Run 4 analyses
    trend = analyze_trend(price, ma20, ma50, ma200)
    structure = analyze_structure(closes, high_52w, low_52w)
    volume = analyze_volume(closes, volumes)
    risk = analyze_risk(price, closes, ma50, ma200, high_52w, low_52w)

    # Weighted score
    available = {
        "trend": trend["score"],
        "structure": structure["score"],
        "volume": volume["score"],
        "risk": risk["score"],
    }
    tech_score = sum(available[k] * WEIGHTS[k] for k in available)
    tech_score = round(_clamp(tech_score), 1)

    # Action mapping
    actions = _map_actions(tech_score)

    # Volume ratio
    vol_ratio = volume.get("volume_ratio")

    # 52w distance
    high_dist = round((high_52w - price) / high_52w * 100, 1) if high_52w > 0 else None
    low_dist = round((price - low_52w) / low_52w * 100, 1) if low_52w > 0 else None

    # Final summary
    summary_parts = [trend["summary"]]
    if structure["status"] in ("breakout", "breakdown"):
        summary_parts.append(structure["summary"])
    if volume["status"] != "neutral":
        summary_parts.append(volume["summary"])
    summary_parts.append(f"技术评分：{tech_score}/100。")

    return {
        "ticker": ticker,
        "technicalScore": tech_score,
        "trend": {"status": trend["status"], "summary": trend["summary"]},
        "structure": {"status": structure["status"], "summary": structure["summary"]},
        "volumeConfirmation": {"status": volume["status"], "summary": volume["summary"]},
        "riskLevel": {
            "stopZone": risk["stopZone"],
            "supportLevel": risk["supportLevel"],
            "resistanceLevel": risk["resistanceLevel"],
            "summary": risk["summary"],
        },
        "indicators": {
            "price": round(price, 2),
            "ma20": round(ma20, 2) if ma20 else None,
            "ma50": round(ma50, 2) if ma50 else None,
            "ma200": round(ma200, 2) if ma200 else None,
            "volumeRatio": vol_ratio,
            "high52wDistancePct": high_dist,
            "low52wDistancePct": low_dist,
        },
        "actionByRegime": actions,
        "finalSummary": " ".join(summary_parts),
    }
