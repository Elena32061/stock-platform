"""
Unit tests for Fundamental Analysis Engine.

Covers 4 required scenarios:
1. High-growth tech stock
2. Mature cash cow
3. Cyclical stock
4. Unprofitable high-valuation stock
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services.fundamental_engine import analyze_fundamentals


def test_1_high_growth_tech():
    """NVDA-like: strong growth, high margins, premium valuation."""
    data = {
        "ticker": "GROWTH",
        "company_name": "Growth Tech Inc",
        "market_cap": 200e9,
        "revenue_growth": 35,
        "earnings_growth": 50,
        "gross_margin": 72,
        "operating_margin": 45,
        "net_margin": 38,
        "roe": 35,
        "operating_cash_flow": 15e9,
        "free_cash_flow": 12e9,
        "total_revenue": 40e9,
        "total_cash": 20e9,
        "total_debt": 5e9,
        "debt_to_equity": 0.3,
        "current_ratio": 2.5,
        "pe_forward": 45,
        "ps_ratio": 15,
        "peg_ratio": 0.9,
        "quarterly_revenue": [11e9, 10e9, 9e9, 8.5e9],
        "quarterly_net_income": [4e9, 3.5e9, 3e9, 2.5e9],
    }
    result = analyze_fundamentals(data)
    assert result["rating"] in ("strong", "good"), f"Expected strong/good, got {result['rating']}"
    assert result["fundamentalScore"] >= 65
    assert result["pillars"]["growthQuality"]["score"] >= 70
    assert result["pillars"]["profitability"]["score"] >= 65
    assert len(result["catalysts"]) > 0
    print(f"  PASS: high-growth tech (score={result['fundamentalScore']}, rating={result['rating']})")


def test_2_mature_cash_cow():
    """JNJ-like: stable, profitable, low growth, reasonable valuation."""
    data = {
        "ticker": "STABLE",
        "company_name": "Stable Corp",
        "market_cap": 400e9,
        "revenue_growth": 3,
        "earnings_growth": 2,
        "gross_margin": 55,
        "operating_margin": 25,
        "net_margin": 18,
        "roe": 22,
        "operating_cash_flow": 20e9,
        "free_cash_flow": 15e9,
        "total_revenue": 90e9,
        "total_cash": 25e9,
        "total_debt": 30e9,
        "debt_to_equity": 0.8,
        "current_ratio": 1.8,
        "pe_forward": 16,
        "ps_ratio": 4.5,
        "peg_ratio": 3.0,
        "quarterly_revenue": [23e9, 22.5e9, 22e9, 22e9],
        "quarterly_net_income": [4.2e9, 4e9, 3.8e9, 3.9e9],
    }
    result = analyze_fundamentals(data)
    assert result["rating"] in ("strong", "good"), f"Expected strong/good, got {result['rating']}"
    assert result["pillars"]["cashFlow"]["score"] >= 65
    assert result["pillars"]["valuation"]["score"] >= 60
    assert result["pillars"]["growthQuality"]["score"] < 65  # growth is limited
    print(f"  PASS: mature cash cow (score={result['fundamentalScore']}, rating={result['rating']})")


def test_3_cyclical_stock():
    """CAT-like: cyclical with moderate everything."""
    data = {
        "ticker": "CYCLE",
        "company_name": "Cyclical Industries",
        "market_cap": 80e9,
        "revenue_growth": -5,
        "earnings_growth": -10,
        "gross_margin": 32,
        "operating_margin": 12,
        "net_margin": 8,
        "roe": 15,
        "operating_cash_flow": 5e9,
        "free_cash_flow": 2e9,
        "total_revenue": 50e9,
        "total_cash": 5e9,
        "total_debt": 15e9,
        "debt_to_equity": 1.5,
        "current_ratio": 1.3,
        "pe_forward": 14,
        "ps_ratio": 1.6,
        "quarterly_revenue": [12e9, 13e9, 12.5e9, 13e9],
        "quarterly_net_income": [1e9, 1.2e9, 0.9e9, 1.1e9],
    }
    result = analyze_fundamentals(data)
    assert result["rating"] in ("neutral", "good"), f"Expected neutral/good, got {result['rating']}"
    assert result["pillars"]["growthQuality"]["score"] < 50  # declining revenue
    assert result["pillars"]["valuation"]["score"] >= 55  # cheap
    assert len(result["risks"]) > 0  # should flag declining revenue
    print(f"  PASS: cyclical stock (score={result['fundamentalScore']}, rating={result['rating']})")


def test_4_unprofitable_high_valuation():
    """Speculative biotech: no profits, high PE, cash burn."""
    data = {
        "ticker": "SPEC",
        "company_name": "Speculative Bio",
        "market_cap": 5e9,
        "revenue_growth": 10,
        "earnings_growth": None,
        "gross_margin": 65,
        "operating_margin": -80,
        "net_margin": -90,
        "roe": -40,
        "operating_cash_flow": -500e6,
        "free_cash_flow": -600e6,
        "total_revenue": 200e6,
        "total_cash": 1e9,
        "total_debt": 200e6,
        "debt_to_equity": 0.2,
        "current_ratio": 3.0,
        "pe_forward": -25,
        "ps_ratio": 25,
        "quarterly_revenue": [55e6, 50e6, 48e6, 45e6],
        "quarterly_net_income": [-150e6, -140e6, -130e6, -120e6],
    }
    result = analyze_fundamentals(data)
    assert result["rating"] in ("weak", "neutral"), f"Expected weak/neutral, got {result['rating']}"
    assert result["fundamentalScore"] < 65  # not "good" despite some positives
    assert result["pillars"]["profitability"]["score"] < 40
    assert result["pillars"]["cashFlow"]["score"] < 40
    assert any("unprofitable" in r.lower() or "negative" in r.lower() or "loss" in r.lower() for r in result["risks"])
    print(f"  PASS: unprofitable high-val (score={result['fundamentalScore']}, rating={result['rating']})")


def test_5_missing_data():
    """Graceful degradation with minimal data."""
    data = {"ticker": "EMPTY", "company_name": "Empty Inc"}
    result = analyze_fundamentals(data)
    assert result["fundamentalScore"] > 0
    assert result["rating"] is not None
    print(f"  PASS: missing data (score={result['fundamentalScore']}, rating={result['rating']})")


def test_6_error_data():
    """Error in data fetch."""
    data = {"ticker": "ERR", "company_name": "Error Corp", "error": "API timeout"}
    result = analyze_fundamentals(data)
    assert result["fundamentalScore"] == 0
    assert result["rating"] == "weak"
    assert len(result["risks"]) > 0
    print(f"  PASS: error handling")


if __name__ == "__main__":
    print("Running Fundamental Analysis Engine tests...\n")
    test_1_high_growth_tech()
    test_2_mature_cash_cow()
    test_3_cyclical_stock()
    test_4_unprofitable_high_valuation()
    test_5_missing_data()
    test_6_error_data()
    print("\nAll tests passed!")
