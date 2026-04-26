"""
Market Regime Engine — Core Analysis.

Determines whether the market favors offensive, balanced, or defensive positioning
based on 4 signals: VIX, SPY daily move, SPY vs MA200, and volume confirmation.

This module is a risk-state engine, NOT a trading prediction model.
"""
from __future__ import annotations
from typing import Optional
from app.services.regime_config import (
    VIX_RISK_ON_THRESHOLD, VIX_RISK_OFF_THRESHOLD,
    SPY_DAY_RISK_ON_THRESHOLD, SPY_DAY_RISK_OFF_THRESHOLD,
    VOLUME_RATIO_THRESHOLD, VOLUME_NOISE_THRESHOLD,
    SCORE_RISK_ON, SCORE_NEUTRAL, SCORE_RISK_OFF,
    WEIGHTS, REGIME_OFFENSIVE_THRESHOLD, REGIME_DEFENSIVE_THRESHOLD,
    POSITIONING,
)


# ── Individual Signal Analyzers ──

def analyze_vix_signal(vix: Optional[float]) -> dict:
    """Analyze VIX level into risk signal."""
    if vix is None:
        return {"signal": "unavailable", "score": None, "value": None}

    if vix < VIX_RISK_ON_THRESHOLD:
        return {"signal": "risk_on", "score": SCORE_RISK_ON, "value": round(vix, 2)}
    elif vix > VIX_RISK_OFF_THRESHOLD:
        return {"signal": "risk_off", "score": SCORE_RISK_OFF, "value": round(vix, 2)}
    else:
        return {"signal": "neutral", "score": SCORE_NEUTRAL, "value": round(vix, 2)}


def analyze_spy_day_signal(spy_change_pct: Optional[float]) -> dict:
    """Analyze SPY daily percentage change into risk signal."""
    if spy_change_pct is None:
        return {"signal": "unavailable", "score": None, "value": None}

    if spy_change_pct > SPY_DAY_RISK_ON_THRESHOLD:
        return {"signal": "risk_on", "score": SCORE_RISK_ON, "value": round(spy_change_pct, 2)}
    elif spy_change_pct < SPY_DAY_RISK_OFF_THRESHOLD:
        return {"signal": "risk_off", "score": SCORE_RISK_OFF, "value": round(spy_change_pct, 2)}
    else:
        return {"signal": "neutral", "score": SCORE_NEUTRAL, "value": round(spy_change_pct, 2)}


def analyze_spy_ma200_signal(spy_above_ma200: Optional[bool]) -> dict:
    """Analyze SPY position relative to MA200."""
    if spy_above_ma200 is None:
        return {"signal": "unavailable", "score": None, "value": None}

    if spy_above_ma200:
        return {"signal": "risk_on", "score": SCORE_RISK_ON, "value": True}
    else:
        return {"signal": "risk_off", "score": SCORE_RISK_OFF, "value": False}


def analyze_volume_confirmation(
    spy_change_pct: Optional[float],
    volume_ratio: Optional[float],
) -> dict:
    """
    Analyze whether volume confirms the day's move.

    volume_ratio = today's volume / 20-day average volume.
    Only confirms when abs(change) >= noise threshold AND volume_ratio >= threshold.
    """
    if spy_change_pct is None or volume_ratio is None:
        return {"signal": "unavailable", "score": None, "value": None}

    # Small moves are noise — don't confirm
    if abs(spy_change_pct) < VOLUME_NOISE_THRESHOLD:
        return {"signal": "neutral", "score": SCORE_NEUTRAL, "value": round(volume_ratio, 2)}

    if volume_ratio >= VOLUME_RATIO_THRESHOLD:
        if spy_change_pct > 0:
            return {"signal": "confirmed_risk_on", "score": SCORE_RISK_ON, "value": round(volume_ratio, 2)}
        else:
            return {"signal": "confirmed_risk_off", "score": SCORE_RISK_OFF, "value": round(volume_ratio, 2)}

    return {"signal": "neutral", "score": SCORE_NEUTRAL, "value": round(volume_ratio, 2)}


# ── Explanation Builder ──

def _build_explanation(regime: str, signals: dict, score: float) -> str:
    """Generate a clear, interpretable explanation of the regime determination."""
    parts = []

    # 1. Mid-term trend health (MA200)
    ma200 = signals["spy_ma200_signal"]
    if ma200["signal"] == "risk_on":
        parts.append("SPY位于MA200上方，中期趋势仍然健康。")
    elif ma200["signal"] == "risk_off":
        parts.append("SPY已跌破MA200，中期趋势走弱。")
    else:
        parts.append("MA200数据不可用，中期趋势状态不明。")

    # 2. Short-term direction + volume confirmation
    day = signals["spy_day_signal"]
    vol = signals["volume_signal"]

    if day["signal"] == "risk_on":
        if vol["signal"] == "confirmed_risk_on":
            parts.append(f"今日+{day['value']}%的涨幅获得放量确认（成交量比率{vol['value']}x），显示真实买盘压力。")
        else:
            parts.append(f"今日+{day['value']}%的涨幅缺乏成交量确认，涨势持续性存疑。")
    elif day["signal"] == "risk_off":
        if vol["signal"] == "confirmed_risk_off":
            parts.append(f"今日{day['value']}%的跌幅获得放量确认（成交量比率{vol['value']}x），显示真实卖盘压力。")
        else:
            parts.append(f"今日{day['value']}%的跌幅发生在正常成交量下，可能是短暂回调而非趋势转变。")
    else:
        if day["value"] is not None:
            parts.append(f"今日{day['value']:+.2f}%的波动处于正常区间，无明确方向性信号。")
        else:
            parts.append("今日SPY数据不可用。")

    # 3. VIX context
    vix = signals["vix_signal"]
    if vix["signal"] == "risk_on":
        parts.append(f"VIX为{vix['value']}，市场恐慌较低，有利于承担风险。")
    elif vix["signal"] == "risk_off":
        parts.append(f"VIX为{vix['value']}，市场恐慌升温，需保持谨慎。")
    elif vix["signal"] == "neutral":
        parts.append(f"VIX为{vix['value']}，处于中性区间，风险偏好无明显极端。")
    else:
        parts.append("VIX数据不可用。")

    # 4. Conclusion
    regime_cn = {"offensive": "进攻", "balanced": "平衡", "defensive": "防守"}
    parts.append(f"综合评分：{score:.0f}/100。当前定位：{regime_cn[regime]}。")

    return " ".join(parts)


# ── Main Engine ──

def analyze_market_regime(
    vix: Optional[float] = None,
    spy_change_pct: Optional[float] = None,
    spy_above_ma200: Optional[bool] = None,
    volume_ratio: Optional[float] = None,
) -> dict:
    """
    Analyze current market regime based on 4 input signals.

    Returns structured result with regime, score, signals, explanation,
    and suggestedPositioning.

    Gracefully degrades when inputs are missing — recalculates weights
    across available signals.
    """
    # Analyze each signal
    vix_result = analyze_vix_signal(vix)
    day_result = analyze_spy_day_signal(spy_change_pct)
    ma200_result = analyze_spy_ma200_signal(spy_above_ma200)
    vol_result = analyze_volume_confirmation(spy_change_pct, volume_ratio)

    signals = {
        "vix_signal": vix_result,
        "spy_day_signal": day_result,
        "spy_ma200_signal": ma200_result,
        "volume_signal": vol_result,
    }

    # Map signal keys to weight keys
    signal_weight_map = {
        "vix_signal": "vix",
        "spy_ma200_signal": "spy_ma200",
        "spy_day_signal": "spy_day",
        "volume_signal": "volume",
    }

    # Calculate weighted score, gracefully handling missing data
    available_scores = {}
    for sig_key, weight_key in signal_weight_map.items():
        score = signals[sig_key]["score"]
        if score is not None:
            available_scores[weight_key] = score

    if not available_scores:
        # All data missing — return unavailable state
        return {
            "regime": "balanced",
            "score": 50,
            "signals": signals,
            "explanation": "所有市场数据暂不可用，默认采用平衡持仓。",
            "suggestedPositioning": POSITIONING["balanced"],
            "data_quality": "none",
        }

    # Re-normalize weights for available signals
    total_weight = sum(WEIGHTS[k] for k in available_scores)
    final_score = sum(
        available_scores[k] * (WEIGHTS[k] / total_weight)
        for k in available_scores
    )

    # Determine regime
    if final_score >= REGIME_OFFENSIVE_THRESHOLD:
        regime = "offensive"
    elif final_score < REGIME_DEFENSIVE_THRESHOLD:
        regime = "defensive"
    else:
        regime = "balanced"

    final_score = round(final_score, 1)

    # Data quality indicator
    missing = [k for k, v in signals.items() if v["score"] is None]
    if not missing:
        data_quality = "full"
    elif len(missing) <= 1:
        data_quality = "partial"
    else:
        data_quality = "degraded"

    explanation = _build_explanation(regime, signals, final_score)

    if data_quality != "full":
        missing_names = [k.replace("_signal", "").replace("_", " ").upper() for k in missing]
        explanation += f" 注意：{', '.join(missing_names)} 数据不可用——评分基于剩余信号计算。"

    return {
        "regime": regime,
        "score": final_score,
        "signals": signals,
        "explanation": explanation,
        "suggestedPositioning": POSITIONING[regime],
        "data_quality": data_quality,
    }
