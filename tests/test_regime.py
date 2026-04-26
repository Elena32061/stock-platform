"""
Unit tests for Market Regime Engine.

Covers all 8 required scenarios from spec.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services.regime import (
    analyze_vix_signal,
    analyze_spy_day_signal,
    analyze_spy_ma200_signal,
    analyze_volume_confirmation,
    analyze_market_regime,
)


def test_1_offensive_all_bullish():
    """Low VIX + SPY above MA200 + up + high volume => offensive"""
    result = analyze_market_regime(
        vix=15.0,
        spy_change_pct=1.5,
        spy_above_ma200=True,
        volume_ratio=1.3,
    )
    assert result["regime"] == "offensive", f"Expected offensive, got {result['regime']}"
    assert result["score"] >= 70
    assert result["signals"]["vix_signal"]["signal"] == "risk_on"
    assert result["signals"]["spy_ma200_signal"]["signal"] == "risk_on"
    assert result["signals"]["spy_day_signal"]["signal"] == "risk_on"
    assert result["signals"]["volume_signal"]["signal"] == "confirmed_risk_on"
    print(f"  PASS: offensive (score={result['score']})")


def test_2_balanced_neutral():
    """Neutral VIX + SPY above MA200 + small move + no volume confirm => balanced"""
    result = analyze_market_regime(
        vix=20.0,
        spy_change_pct=0.3,
        spy_above_ma200=True,
        volume_ratio=0.9,
    )
    assert result["regime"] == "balanced", f"Expected balanced, got {result['regime']}"
    assert 40 <= result["score"] < 70
    assert result["signals"]["volume_signal"]["signal"] == "neutral"
    print(f"  PASS: balanced (score={result['score']})")


def test_3_defensive_all_bearish():
    """High VIX + SPY below MA200 + down + high volume => defensive"""
    result = analyze_market_regime(
        vix=30.0,
        spy_change_pct=-2.0,
        spy_above_ma200=False,
        volume_ratio=1.5,
    )
    assert result["regime"] == "defensive", f"Expected defensive, got {result['regime']}"
    assert result["score"] < 40
    assert result["signals"]["vix_signal"]["signal"] == "risk_off"
    assert result["signals"]["volume_signal"]["signal"] == "confirmed_risk_off"
    print(f"  PASS: defensive (score={result['score']})")


def test_4_low_vix_but_below_ma200():
    """Low VIX but SPY below MA200 => should NOT be offensive"""
    result = analyze_market_regime(
        vix=15.0,
        spy_change_pct=0.5,
        spy_above_ma200=False,
        volume_ratio=1.0,
    )
    assert result["regime"] != "offensive", f"Should not be offensive when below MA200, got {result['regime']}"
    print(f"  PASS: not offensive when below MA200 (regime={result['regime']}, score={result['score']})")


def test_5_up_but_low_volume():
    """Up day but shrinking volume => volume neutral"""
    result = analyze_volume_confirmation(spy_change_pct=1.5, volume_ratio=0.8)
    assert result["signal"] == "neutral"
    print("  PASS: up + low volume = neutral")


def test_6_down_but_low_volume():
    """Down day but shrinking volume => volume neutral"""
    result = analyze_volume_confirmation(spy_change_pct=-1.5, volume_ratio=0.7)
    assert result["signal"] == "neutral"
    print("  PASS: down + low volume = neutral")


def test_7_small_move_high_volume():
    """Small move + high volume => neutral (noise filter)"""
    result = analyze_volume_confirmation(spy_change_pct=0.1, volume_ratio=1.5)
    assert result["signal"] == "neutral"
    print("  PASS: small move + high volume = neutral (noise filtered)")


def test_8_missing_data_graceful():
    """Missing data => graceful degradation, no crash"""
    # All missing
    result = analyze_market_regime()
    assert result["regime"] == "balanced"
    assert result["data_quality"] == "none"

    # Partial missing
    result2 = analyze_market_regime(vix=15.0, spy_above_ma200=True)
    assert result2["regime"] is not None
    assert result2["data_quality"] in ("partial", "degraded")
    assert "数据不可用" in result2["explanation"]

    print(f"  PASS: graceful degradation (all missing={result['regime']}, partial={result2['regime']})")


def test_signal_scores():
    """Verify individual signal score mappings."""
    assert analyze_vix_signal(12.0)["score"] == 100
    assert analyze_vix_signal(20.0)["score"] == 50
    assert analyze_vix_signal(30.0)["score"] == 0
    assert analyze_vix_signal(None)["score"] is None

    assert analyze_spy_day_signal(2.0)["score"] == 100
    assert analyze_spy_day_signal(0.0)["score"] == 50
    assert analyze_spy_day_signal(-2.0)["score"] == 0

    assert analyze_spy_ma200_signal(True)["score"] == 100
    assert analyze_spy_ma200_signal(False)["score"] == 0
    assert analyze_spy_ma200_signal(None)["score"] is None

    print("  PASS: all signal score mappings correct")


if __name__ == "__main__":
    print("Running Market Regime Engine tests...\n")
    test_1_offensive_all_bullish()
    test_2_balanced_neutral()
    test_3_defensive_all_bearish()
    test_4_low_vix_but_below_ma200()
    test_5_up_but_low_volume()
    test_6_down_but_low_volume()
    test_7_small_move_high_volume()
    test_8_missing_data_graceful()
    test_signal_scores()
    print("\nAll tests passed!")
