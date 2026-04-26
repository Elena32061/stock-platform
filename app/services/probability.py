"""
Per-stock daily up-probability model.

Combines 5 dimensions into a 0-100% probability:
  1. Market environment (25%) — VIX, SPY trend, Fear&Greed
  2. Money flow (25%)         — OBV trend, volume vs average
  3. Technical momentum (25%) — RSI, price vs MA20/MA60
  4. Catalyst proximity (15%) — days until next catalyst
  5. Recent momentum (10%)    — 5-day and 20-day returns

Each dimension scores 0-100, then weighted average = up probability.
"""

from __future__ import annotations
from typing import Optional


def _clamp(v: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, v))


# ---------- Dimension 1: Market Environment (25%) ----------

def score_market(vix: float, spy_above_ma200: bool, fear_greed: int) -> float:
    """Score overall market conditions. Higher = more bullish."""
    if vix <= 15:
        vix_score = 40
    elif vix <= 20:
        vix_score = 30 + (20 - vix) * 2
    elif vix <= 25:
        vix_score = 15 + (25 - vix) * 3
    elif vix <= 30:
        vix_score = 5 + (30 - vix) * 2
    else:
        vix_score = max(0, 5 - (vix - 30))

    trend_score = 30 if spy_above_ma200 else 5
    fg_score = fear_greed * 0.3

    return _clamp(vix_score + trend_score + fg_score)


# ---------- Dimension 2: Money Flow (25%) ----------

def score_money_flow(closes: list[float], volumes: list[int]) -> float:
    """Score money flow using OBV trend and volume analysis."""
    if len(closes) < 21 or len(volumes) < 21:
        return 50.0

    obv = 0
    obv_series = []
    for i in range(1, len(closes)):
        if closes[i] > closes[i - 1]:
            obv += volumes[i]
        elif closes[i] < closes[i - 1]:
            obv -= volumes[i]
        obv_series.append(obv)

    if len(obv_series) >= 20:
        recent_obv = sum(obv_series[-5:]) / 5
        earlier_obv = sum(obv_series[-20:-5]) / 15
        if earlier_obv != 0:
            obv_change = (recent_obv - earlier_obv) / abs(earlier_obv)
        else:
            obv_change = 0
        obv_score = _clamp(25 + obv_change * 100, 0, 50)
    else:
        obv_score = 25

    recent_vol = sum(volumes[-5:]) / 5
    avg_vol = sum(volumes[-20:]) / 20
    if avg_vol > 0:
        vol_ratio = recent_vol / avg_vol
        last_return = (closes[-1] / closes[-6] - 1) if closes[-6] != 0 else 0
        if last_return > 0 and vol_ratio > 1.2:
            vol_score = _clamp(30 + (vol_ratio - 1) * 20, 30, 50)
        elif last_return < 0 and vol_ratio > 1.2:
            vol_score = _clamp(20 - (vol_ratio - 1) * 20, 0, 20)
        else:
            vol_score = 25
    else:
        vol_score = 25

    return _clamp(obv_score + vol_score)


# ---------- Dimension 3: Technical Momentum (25%) ----------

def _calc_rsi(closes: list[float], period: int = 14) -> Optional[float]:
    if len(closes) < period + 1:
        return None
    gains = []
    losses = []
    for i in range(len(closes) - period, len(closes)):
        diff = closes[i] - closes[i - 1]
        gains.append(max(diff, 0))
        losses.append(max(-diff, 0))
    avg_gain = sum(gains) / period
    avg_loss = sum(losses) / period
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))


def score_technical(closes: list[float]) -> float:
    """Score technical momentum: RSI + price vs moving averages."""
    if len(closes) < 60:
        return 50.0

    price = closes[-1]

    rsi = _calc_rsi(closes)
    if rsi is None:
        rsi_score = 20
    elif rsi <= 30:
        rsi_score = 35
    elif rsi <= 40:
        rsi_score = 30
    elif rsi <= 60:
        rsi_score = 20 + (rsi - 40)
    elif rsi <= 70:
        rsi_score = 25
    else:
        rsi_score = max(0, 20 - (rsi - 70) * 2)

    ma20 = sum(closes[-20:]) / 20
    pct_from_ma20 = (price / ma20 - 1) * 100
    if pct_from_ma20 > 0:
        ma20_score = _clamp(15 + min(pct_from_ma20 * 2, 15), 15, 30)
    else:
        ma20_score = _clamp(15 + pct_from_ma20 * 1.5, 0, 15)

    ma60 = sum(closes[-60:]) / 60
    pct_from_ma60 = (price / ma60 - 1) * 100
    if pct_from_ma60 > 0:
        ma60_score = _clamp(15 + min(pct_from_ma60 * 1.5, 15), 15, 30)
    else:
        ma60_score = _clamp(15 + pct_from_ma60, 0, 15)

    return _clamp(rsi_score + ma20_score + ma60_score)


# ---------- Dimension 4: Catalyst Proximity (15%) ----------

def score_catalyst(days_until: Optional[int]) -> float:
    """Score based on catalyst proximity. Near catalyst = higher score."""
    if days_until is None or days_until < 0:
        return 35.0

    if days_until == 0:
        return 80.0
    elif days_until <= 7:
        return 75.0
    elif days_until <= 14:
        return 65.0
    elif days_until <= 30:
        return 55.0
    elif days_until <= 60:
        return 45.0
    else:
        return 35.0


# ---------- Dimension 5: Recent Momentum (10%) ----------

def score_momentum(closes: list[float]) -> float:
    """Score recent price momentum — 5-day and 20-day returns."""
    if len(closes) < 21:
        return 50.0

    price = closes[-1]
    ret_5d = (price / closes[-6] - 1) * 100 if closes[-6] != 0 else 0
    ret_20d = (price / closes[-21] - 1) * 100 if closes[-21] != 0 else 0

    if ret_5d > 15:
        mom5_score = 20
    elif ret_5d > 0:
        mom5_score = 25 + min(ret_5d * 1.5, 25)
    elif ret_5d > -5:
        mom5_score = 25 + ret_5d * 3
    else:
        mom5_score = max(0, 10 + ret_5d * 1.5)

    if ret_20d > 30:
        mom20_score = 15
    elif ret_20d > 0:
        mom20_score = 25 + min(ret_20d, 25)
    elif ret_20d > -10:
        mom20_score = 25 + ret_20d * 2
    else:
        mom20_score = max(0, 5 + ret_20d)

    return _clamp(mom5_score + mom20_score)


# ---------- Combined Probability ----------

WEIGHTS = {
    "market": 0.25,
    "money_flow": 0.25,
    "technical": 0.25,
    "catalyst": 0.15,
    "momentum": 0.10,
}


def calc_up_probability(
    vix: float,
    spy_above_ma200: bool,
    fear_greed: int,
    closes: list[float],
    volumes: list[int],
    days_until_catalyst: Optional[int] = None,
) -> dict:
    """Calculate the up-probability for a single stock."""
    market = score_market(vix, spy_above_ma200, fear_greed)
    money = score_money_flow(closes, volumes)
    tech = score_technical(closes)
    catalyst = score_catalyst(days_until_catalyst)
    momentum = score_momentum(closes)

    probability = (
        market * WEIGHTS["market"]
        + money * WEIGHTS["money_flow"]
        + tech * WEIGHTS["technical"]
        + catalyst * WEIGHTS["catalyst"]
        + momentum * WEIGHTS["momentum"]
    )

    if probability >= 65:
        action = "add"
        action_label = "建议加仓"
    elif probability >= 50:
        action = "hold"
        action_label = "持有观望"
    elif probability >= 40:
        action = "watch"
        action_label = "谨慎观察"
    else:
        action = "reduce"
        action_label = "建议减仓"

    return {
        "probability": round(probability, 1),
        "action": action,
        "actionLabel": action_label,
        "breakdown": {
            "market": round(market, 1),
            "moneyFlow": round(money, 1),
            "technical": round(tech, 1),
            "catalyst": round(catalyst, 1),
            "momentum": round(momentum, 1),
        },
        "weights": WEIGHTS,
    }
