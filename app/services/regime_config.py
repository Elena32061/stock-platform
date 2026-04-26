"""
Market Regime Engine — Configuration.

All thresholds, weights, and regime mappings are defined here.
Easy to tune without touching analysis logic.
"""

# ── VIX Signal Thresholds ──
VIX_RISK_ON_THRESHOLD = 18      # VIX < 18 => risk_on
VIX_RISK_OFF_THRESHOLD = 25     # VIX > 25 => risk_off

# ── SPY Daily Move Thresholds ──
SPY_DAY_RISK_ON_THRESHOLD = 1.0    # > +1% => risk_on
SPY_DAY_RISK_OFF_THRESHOLD = -1.0  # < -1% => risk_off

# ── Volume Confirmation Thresholds ──
VOLUME_RATIO_THRESHOLD = 1.1       # volumeRatio >= 1.1 => confirmed
VOLUME_NOISE_THRESHOLD = 0.3       # abs(change) < 0.3% => neutral regardless

# ── Signal Scores ──
SCORE_RISK_ON = 100
SCORE_NEUTRAL = 50
SCORE_RISK_OFF = 0

# ── Signal Weights (must sum to 1.0) ──
WEIGHTS = {
    "vix": 0.30,
    "spy_ma200": 0.30,
    "spy_day": 0.20,
    "volume": 0.20,
}

# ── Regime Thresholds ──
REGIME_OFFENSIVE_THRESHOLD = 70    # score >= 70 => offensive
REGIME_DEFENSIVE_THRESHOLD = 40    # score < 40  => defensive
# 40 <= score < 70 => balanced

# ── Suggested Positioning Templates ──
POSITIONING = {
    "offensive": {
        "high_beta": 45,
        "core_beta": 35,
        "low_beta_defensive": 10,
        "cash": 10,
    },
    "balanced": {
        "high_beta": 25,
        "core_beta": 40,
        "low_beta_defensive": 20,
        "cash": 15,
    },
    "defensive": {
        "high_beta": 10,
        "core_beta": 30,
        "low_beta_defensive": 30,
        "cash": 30,
    },
}
