"""
Unit tests for Technical Analysis Engine.

Covers 4 required scenarios + edge cases.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services.technical import analyze_technicals


def _make_prices(start, trend, days, volatility=0.02):
    """Generate synthetic price series."""
    import random
    random.seed(42)
    closes = [start]
    volumes = [1_000_000]
    for i in range(1, days):
        change = trend + random.uniform(-volatility, volatility)
        closes.append(round(closes[-1] * (1 + change), 2))
        volumes.append(int(1_000_000 * (1 + random.uniform(-0.3, 0.3))))
    return closes, volumes


def test_1_strong_uptrend_breakout():
    """Strong trend + breakout + high volume => high score, offensive=buy"""
    # Steady uptrend over 300 days
    closes, volumes = _make_prices(50, 0.003, 300)
    # Spike volume on last day
    volumes[-1] = int(volumes[-1] * 2.0)

    result = analyze_technicals("BULL", closes, volumes)

    assert result["trend"]["status"] == "uptrend", f"Expected uptrend, got {result['trend']['status']}"
    assert result["technicalScore"] >= 65, f"Expected high score, got {result['technicalScore']}"
    assert result["actionByRegime"]["offensive"] in ("buy", "add"), f"Expected buy/add in offensive, got {result['actionByRegime']['offensive']}"
    print(f"  PASS: strong uptrend (score={result['technicalScore']}, trend={result['trend']['status']}, structure={result['structure']['status']})")


def test_2_high_consolidation_low_volume():
    """Near highs but shrinking volume => moderate score"""
    # Up then flat
    closes_up, vols_up = _make_prices(50, 0.004, 250)
    closes_flat, vols_flat = _make_prices(closes_up[-1], 0.0, 50, volatility=0.01)
    # Lower volume in flat period
    vols_flat = [int(v * 0.5) for v in vols_flat]

    closes = closes_up + closes_flat
    volumes = vols_up + vols_flat

    result = analyze_technicals("FLAT", closes, volumes)

    assert result["structure"]["status"] in ("range", "pullback"), f"Expected range/pullback, got {result['structure']['status']}"
    assert result["volumeConfirmation"]["status"] in ("neutral",), f"Expected neutral volume, got {result['volumeConfirmation']['status']}"
    print(f"  PASS: consolidation (score={result['technicalScore']}, structure={result['structure']['status']}, vol={result['volumeConfirmation']['status']})")


def test_3_below_ma200_weak():
    """Price below MA200 => downtrend, low score, defensive=avoid"""
    # Down trend
    closes, volumes = _make_prices(100, -0.003, 300)

    result = analyze_technicals("WEAK", closes, volumes)

    assert result["trend"]["status"] == "downtrend", f"Expected downtrend, got {result['trend']['status']}"
    assert result["technicalScore"] < 40, f"Expected low score, got {result['technicalScore']}"
    assert result["actionByRegime"]["defensive"] in ("avoid", "reduce"), f"Expected avoid/reduce in defensive, got {result['actionByRegime']['defensive']}"
    print(f"  PASS: weak stock (score={result['technicalScore']}, trend={result['trend']['status']}, defensive={result['actionByRegime']['defensive']})")


def test_4_range_bound():
    """Sideways oscillation => range structure, moderate score"""
    import math
    # End in middle of range (not at peak) to avoid false breakout
    closes = [100 + 5 * math.sin(i * 0.15) for i in range(300)]
    closes[-1] = 100.0  # force last price to mid-range
    volumes = [1_000_000] * 300

    result = analyze_technicals("SIDE", closes, volumes)

    assert result["structure"]["status"] in ("range", "pullback"), f"Expected range, got {result['structure']['status']}"
    assert 25 < result["technicalScore"] < 75, f"Expected moderate score, got {result['technicalScore']}"
    print(f"  PASS: range-bound (score={result['technicalScore']}, structure={result['structure']['status']})")


def test_5_insufficient_data():
    """Very little data => graceful degradation"""
    result = analyze_technicals("NEW", [100, 101, 102], [1000, 1100, 1200])

    assert result["technicalScore"] == 50
    assert "Insufficient" in result["finalSummary"]
    print(f"  PASS: insufficient data handled gracefully")


def test_6_action_matrix():
    """Same stock gets different actions per regime"""
    # Strong stock
    closes, volumes = _make_prices(50, 0.003, 300)
    volumes[-1] = int(volumes[-1] * 2.0)
    result = analyze_technicals("TEST", closes, volumes)

    actions = result["actionByRegime"]
    # In strong technicals: offensive should be more aggressive than defensive
    action_rank = {"buy": 5, "add": 4, "hold": 3, "reduce": 2, "avoid": 1}
    assert action_rank[actions["offensive"]] >= action_rank[actions["defensive"]], \
        f"Offensive ({actions['offensive']}) should be >= defensive ({actions['defensive']})"
    print(f"  PASS: action differentiation (off={actions['offensive']}, bal={actions['balanced']}, def={actions['defensive']})")


if __name__ == "__main__":
    print("Running Technical Analysis Engine tests...\n")
    test_1_strong_uptrend_breakout()
    test_2_high_consolidation_low_volume()
    test_3_below_ma200_weak()
    test_4_range_bound()
    test_5_insufficient_data()
    test_6_action_matrix()
    print("\nAll tests passed!")
