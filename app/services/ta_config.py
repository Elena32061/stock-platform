"""
Technical Analysis Engine — Configuration.

All thresholds and weights for trend, structure, volume, and risk analysis.
"""

# ── Weights (must sum to 1.0) ──
WEIGHTS = {
    "trend": 0.35,
    "structure": 0.25,
    "volume": 0.20,
    "risk": 0.20,
}

# ── MA Periods ──
MA_SHORT = 20
MA_MID = 50
MA_LONG = 200

# ── Volume ──
VOLUME_AVG_PERIOD = 20
VOLUME_HIGH_RATIO = 1.3     # ratio >= 1.3 => above-average volume
VOLUME_LOW_RATIO = 0.7      # ratio <= 0.7 => below-average volume

# ── Structure ──
HIGH_52W_NEAR_PCT = 5.0     # within 5% of 52w high => near high
BREAKOUT_LOOKBACK = 20      # days to look back for range breakout
BREAKDOWN_LOOKBACK = 20

# ── Action Mapping ──
# technicalScore thresholds for action recommendations
ACTION_STRONG = 75      # score >= 75 => strong technicals
ACTION_MODERATE = 50    # 50 <= score < 75 => moderate
ACTION_WEAK = 30        # 30 <= score < 50 => weak
# score < 30 => very weak

# Action matrix: (technical_bucket, regime) => action
# technical_bucket: "strong" | "moderate" | "weak" | "very_weak"
ACTION_MATRIX = {
    ("strong", "offensive"):   "buy",
    ("strong", "balanced"):    "add",
    ("strong", "defensive"):   "hold",
    ("moderate", "offensive"):  "add",
    ("moderate", "balanced"):   "hold",
    ("moderate", "defensive"):  "hold",
    ("weak", "offensive"):      "hold",
    ("weak", "balanced"):       "reduce",
    ("weak", "defensive"):      "reduce",
    ("very_weak", "offensive"): "reduce",
    ("very_weak", "balanced"):  "avoid",
    ("very_weak", "defensive"): "avoid",
}
