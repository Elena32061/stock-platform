"""
Fundamental Analysis Engine — Configuration.

Weights, thresholds, and rating boundaries for 6-pillar analysis.
"""

# ── Pillar Weights (must sum to 1.0) ──
WEIGHTS = {
    "business_quality": 0.25,
    "growth_quality": 0.20,
    "profitability": 0.15,
    "cash_flow": 0.15,
    "balance_sheet": 0.15,
    "valuation": 0.10,
}

# ── Rating Thresholds ──
RATING_STRONG = 80      # >= 80
RATING_GOOD = 65        # 65-79
RATING_NEUTRAL = 45     # 45-64
# < 45 => weak

# ── Growth Thresholds ──
REVENUE_GROWTH_STRONG = 20      # >20% YoY = strong growth
REVENUE_GROWTH_MODERATE = 5     # 5-20% = moderate
REVENUE_GROWTH_WEAK = 0         # 0-5% = slow
# < 0 = declining

# ── Profitability Thresholds ──
GROSS_MARGIN_EXCELLENT = 60     # >60% gross margin
GROSS_MARGIN_GOOD = 40          # 40-60%
GROSS_MARGIN_FAIR = 20          # 20-40%

NET_MARGIN_POSITIVE = 0         # >0 = profitable
OPERATING_MARGIN_STRONG = 20    # >20% operating margin

# ── Cash Flow ──
FCF_MARGIN_STRONG = 15          # FCF/Revenue > 15%
FCF_MARGIN_MODERATE = 5         # 5-15%

# ── Balance Sheet ──
DEBT_TO_EQUITY_LOW = 0.5        # <0.5 = conservative
DEBT_TO_EQUITY_HIGH = 2.0       # >2.0 = leveraged
CURRENT_RATIO_SAFE = 1.5        # >1.5 = comfortable liquidity

# ── Valuation ──
PE_CHEAP = 15
PE_FAIR = 30
PE_EXPENSIVE = 60
PS_CHEAP = 3
PS_FAIR = 10
PS_EXPENSIVE = 30
