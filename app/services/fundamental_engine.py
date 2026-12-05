"""
Fundamental Analysis Engine.

Evaluates stock quality across 6 pillars:
1. Business Quality (25%)
2. Growth Quality (20%)
3. Profitability (15%)
4. Cash Flow (15%)
5. Balance Sheet (15%)
6. Valuation (10%)

Data acquisition is decoupled — this module operates on a standardized
StockData dict, not raw API responses.
"""
from __future__ import annotations
import asyncio
from typing import Optional
from app.services.fa_config import (
    WEIGHTS, RATING_STRONG, RATING_GOOD, RATING_NEUTRAL,
    REVENUE_GROWTH_STRONG, REVENUE_GROWTH_MODERATE,
    GROSS_MARGIN_EXCELLENT, GROSS_MARGIN_GOOD, GROSS_MARGIN_FAIR,
    NET_MARGIN_POSITIVE, OPERATING_MARGIN_STRONG,
    FCF_MARGIN_STRONG, FCF_MARGIN_MODERATE,
    DEBT_TO_EQUITY_LOW, DEBT_TO_EQUITY_HIGH, CURRENT_RATIO_SAFE,
    PE_CHEAP, PE_FAIR, PE_EXPENSIVE, PS_CHEAP, PS_FAIR, PS_EXPENSIVE,
)


def _clamp(v: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, v))


def _rating(score: float) -> str:
    if score >= RATING_STRONG:
        return "strong"
    elif score >= RATING_GOOD:
        return "good"
    elif score >= RATING_NEUTRAL:
        return "neutral"
    return "weak"


# ═══════════════════════════════════════════════════════════
# Data Acquisition Layer
# ═══════════════════════════════════════════════════════════

async def fetch_stock_data(ticker: str) -> dict:
    """Fetch standardized stock data without blocking the event loop."""
    return await asyncio.to_thread(_fetch_stock_data_sync, ticker)


def _fetch_stock_data_sync(ticker: str, stock=None) -> dict:
    """Synchronous yfinance implementation shared by page and worker paths."""
    try:
        if stock is None:
            import yfinance as yf
            stock = yf.Ticker(ticker)
        try:
            info = stock.info or {}
        except Exception:
            info = {}
        if not info or info.get("trailingPegRatio") is None and info.get("marketCap") is None:
            # yfinance returned empty/invalid data
            if not info.get("longName") and not info.get("marketCap"):
                return {"ticker": ticker, "company_name": ticker, "error": f"yfinance返回空数据（{ticker}）"}

        data = {
            "ticker": ticker,
            "company_name": info.get("longName", ticker),
            "sector": info.get("sector"),
            "industry": info.get("industry"),
            "market_cap": info.get("marketCap"),
            "beta": info.get("beta"),
        }

        # Valuation
        data["pe_trailing"] = info.get("trailingPE")
        data["pe_forward"] = info.get("forwardPE")
        data["ps_ratio"] = info.get("priceToSalesTrailing12Months")
        data["pb_ratio"] = info.get("priceToBook")
        data["ev_ebitda"] = info.get("enterpriseToEbitda")
        data["peg_ratio"] = info.get("pegRatio")

        # Profitability
        data["gross_margin"] = _pct(info.get("grossMargins"))
        data["operating_margin"] = _pct(info.get("operatingMargins"))
        data["net_margin"] = _pct(info.get("profitMargins"))
        data["roe"] = _pct(info.get("returnOnEquity"))
        data["roa"] = _pct(info.get("returnOnAssets"))

        # Growth
        data["revenue_growth"] = _pct(info.get("revenueGrowth"))
        data["earnings_growth"] = _pct(info.get("earningsGrowth"))

        # Cash flow
        data["operating_cash_flow"] = info.get("operatingCashflow")
        data["free_cash_flow"] = info.get("freeCashflow")
        data["total_revenue"] = info.get("totalRevenue")

        # Balance sheet
        data["total_cash"] = info.get("totalCash")
        data["total_debt"] = info.get("totalDebt")
        data["total_assets"] = None  # not directly in info
        data["book_value_per_share"] = info.get("bookValue")
        data["shares_outstanding"] = info.get("sharesOutstanding")
        data["current_ratio"] = info.get("currentRatio")
        data["debt_to_equity"] = info.get("debtToEquity")
        if data["debt_to_equity"]:
            data["debt_to_equity"] = data["debt_to_equity"] / 100  # yfinance returns as percentage

        # Quarterly revenue trend (last 4 quarters)
        data["quarterly_revenue"] = []
        data["quarterly_net_income"] = []
        try:
            q_stmt = stock.quarterly_income_stmt
            if q_stmt is not None and not q_stmt.empty:
                for col in q_stmt.columns[:4]:
                    rev = _safe_float(q_stmt, "Total Revenue", col)
                    ni = _safe_float(q_stmt, "Net Income", col)
                    data["quarterly_revenue"].append(rev)
                    data["quarterly_net_income"].append(ni)
        except Exception:
            pass

        # Analyst data
        data["recommendation"] = info.get("recommendationKey")
        data["target_mean"] = info.get("targetMeanPrice")
        data["target_high"] = info.get("targetHighPrice")
        data["target_low"] = info.get("targetLowPrice")
        data["num_analysts"] = info.get("numberOfAnalystOpinions")

        return data

    except Exception as e:
        return {"ticker": ticker, "company_name": ticker, "error": str(e)}


def _pct(val) -> Optional[float]:
    """Convert decimal ratio to percentage."""
    if val is None:
        return None
    return round(val * 100, 2)


def _safe_float(df, row_key, col):
    try:
        val = df.loc[row_key, col]
        return float(val) if val is not None else None
    except (KeyError, TypeError):
        return None


# ═══════════════════════════════════════════════════════════
# Analysis Layer — 6 Pillar Scorers
# ═══════════════════════════════════════════════════════════

def score_business_quality(data: dict) -> dict:
    """
    Score business quality: market cap, sector clarity, moat indicators.
    Uses market cap as proxy for established business + margins as moat signal.
    """
    score = 50  # base
    parts = []

    mc = data.get("market_cap")
    if mc:
        if mc >= 100e9:
            score += 20
            parts.append("大型市值，市场地位稳固")
        elif mc >= 10e9:
            score += 10
            parts.append("中型市值，具有一定规模")
        elif mc >= 1e9:
            score += 0
            parts.append("小型市值，规模有限")
        else:
            score -= 10
            parts.append("微型市值，业务规模存疑")

    gm = data.get("gross_margin")
    if gm is not None:
        if gm >= GROSS_MARGIN_EXCELLENT:
            score += 20
            parts.append(f"毛利率高达{gm:.0f}%，定价权强或产品差异化明显")
        elif gm >= GROSS_MARGIN_GOOD:
            score += 10
            parts.append(f"毛利率{gm:.0f}%，表现尚可")
        elif gm >= GROSS_MARGIN_FAIR:
            score += 0
            parts.append(f"毛利率{gm:.0f}%，定价权有限")
        else:
            score -= 10
            parts.append(f"毛利率{gm:.0f}%偏低，业务可能同质化")

    roe = data.get("roe")
    if roe is not None:
        if roe >= 20:
            score += 10
            parts.append(f"ROE高达{roe:.0f}%，资本使用效率优秀")
        elif roe >= 10:
            score += 5
        elif roe < 0:
            score -= 10
            parts.append(f"ROE为负（{roe:.0f}%）")

    if not parts:
        parts.append("业务质量评估数据不足")

    return {"score": _clamp(score), "summary": ". ".join(parts) + "."}


def score_growth_quality(data: dict) -> dict:
    """Score growth: revenue growth trend, earnings growth, quarterly trend."""
    score = 50
    parts = []

    rg = data.get("revenue_growth")
    if rg is not None:
        if rg >= REVENUE_GROWTH_STRONG:
            score += 25
            parts.append(f"营收同比增长{rg:.0f}%，增长动能强劲")
        elif rg >= REVENUE_GROWTH_MODERATE:
            score += 10
            parts.append(f"营收同比增长{rg:.0f}%，增速适中")
        elif rg >= 0:
            score += 0
            parts.append(f"营收同比增速偏慢，仅{rg:.0f}%")
        else:
            score -= 15
            parts.append(f"营收同比下滑{rg:.0f}%，增长存疑")

    eg = data.get("earnings_growth")
    if eg is not None:
        if eg >= 20:
            score += 15
            parts.append(f"盈利增长{eg:.0f}%")
        elif eg >= 0:
            score += 5
        elif eg < -10:
            score -= 10
            parts.append(f"盈利下滑{eg:.0f}%")

    # Quarterly trend: is growth accelerating or decelerating?
    qr = data.get("quarterly_revenue", [])
    if len(qr) >= 2 and qr[0] and qr[1]:
        # qr[0] is most recent, qr[1] is previous
        if qr[0] > qr[1]:
            score += 5
            parts.append("单季度营收环比改善")
        elif qr[0] < qr[1] * 0.95:
            score -= 5
            parts.append("单季度营收环比下滑")

    if not parts:
        parts.append("增长数据不足")

    return {"score": _clamp(score), "summary": ". ".join(parts) + "."}


def score_profitability(data: dict) -> dict:
    """Score profitability: gross/operating/net margins and stability."""
    score = 50
    parts = []

    gm = data.get("gross_margin")
    om = data.get("operating_margin")
    nm = data.get("net_margin")

    if gm is not None:
        if gm >= GROSS_MARGIN_EXCELLENT:
            score += 15
        elif gm >= GROSS_MARGIN_GOOD:
            score += 8
        elif gm < GROSS_MARGIN_FAIR:
            score -= 10

    if om is not None:
        if om >= OPERATING_MARGIN_STRONG:
            score += 15
            parts.append(f"营业利润率{om:.0f}%，运营效率良好")
        elif om >= 10:
            score += 5
            parts.append(f"营业利润率{om:.0f}%，尚可接受")
        elif om >= 0:
            parts.append(f"营业利润率偏薄，仅{om:.0f}%")
        else:
            score -= 15
            parts.append(f"营业亏损（利润率{om:.0f}%），尚未盈利")

    if nm is not None:
        if nm > NET_MARGIN_POSITIVE:
            score += 10
            parts.append(f"净利润率{nm:.0f}%")
        else:
            score -= 10
            parts.append(f"净亏损（利润率{nm:.0f}%）")

    # Check margin trend via quarterly net income
    qni = data.get("quarterly_net_income", [])
    if len(qni) >= 2 and qni[0] is not None and qni[1] is not None:
        if qni[0] > 0 and qni[1] > 0 and qni[0] > qni[1]:
            score += 5
            parts.append("盈利能力环比改善")
        elif qni[0] is not None and qni[1] is not None and qni[0] < qni[1]:
            score -= 5
            parts.append("盈利能力环比恶化")

    if not parts:
        parts.append("盈利能力数据不足")

    return {"score": _clamp(score), "summary": ". ".join(parts) + "."}


def score_cash_flow(data: dict) -> dict:
    """Score cash flow quality: OCF, FCF, FCF margin, cash vs profit consistency."""
    score = 50
    parts = []

    ocf = data.get("operating_cash_flow")
    fcf = data.get("free_cash_flow")
    revenue = data.get("total_revenue")

    if ocf is not None:
        if ocf > 0:
            score += 15
            parts.append("经营现金流为正")
        else:
            score -= 15
            parts.append("经营现金流为负，持续消耗现金")

    if fcf is not None:
        if fcf > 0:
            score += 10
            if revenue and revenue > 0:
                fcf_margin = fcf / revenue * 100
                if fcf_margin >= FCF_MARGIN_STRONG:
                    score += 10
                    parts.append(f"FCF利润率{fcf_margin:.0f}%，现金生成能力强")
                elif fcf_margin >= FCF_MARGIN_MODERATE:
                    score += 5
                    parts.append(f"FCF利润率{fcf_margin:.0f}%，适中")
                else:
                    parts.append(f"FCF利润率{fcf_margin:.0f}%，偏薄")
            else:
                parts.append("自由现金流为正")
        else:
            score -= 10
            parts.append("自由现金流为负，公司无法自我造血")

    # Cash vs profit consistency
    qni = data.get("quarterly_net_income", [])
    if ocf is not None and qni and qni[0] is not None:
        recent_ni = qni[0] * 4  # annualize
        if recent_ni > 0 and ocf > 0:
            ratio = ocf / recent_ni
            if ratio >= 0.8:
                score += 5
                parts.append("现金流与账面盈利吻合，质量较高")
            elif ratio < 0.5:
                score -= 5
                parts.append("现金流远低于账面盈利，存在质量隐忧")

    if not parts:
        parts.append("现金流数据不足")

    return {"score": _clamp(score), "summary": ". ".join(parts) + "."}


def score_balance_sheet(data: dict) -> dict:
    """Score balance sheet health: cash, debt, liquidity, leverage."""
    score = 60  # start slightly above neutral — most companies are fine
    parts = []

    cash = data.get("total_cash")
    debt = data.get("total_debt")
    de = data.get("debt_to_equity")
    cr = data.get("current_ratio")

    if cash is not None and debt is not None:
        if cash > debt:
            score += 15
            parts.append(f"净现金头寸（现金${cash/1e9:.1f}B > 债务${debt/1e9:.1f}B）")
        elif debt > 0:
            net_debt = debt - cash
            parts.append(f"净负债${net_debt/1e9:.1f}B")
            if net_debt / max(cash, 1) > 3:
                score -= 15
                parts.append("债务远超现金储备")
    elif cash and not debt:
        score += 10
        parts.append("持有现金，无重大债务")

    if de is not None:
        if de < DEBT_TO_EQUITY_LOW:
            score += 10
            parts.append(f"财务杠杆保守（D/E {de:.1f}）")
        elif de > DEBT_TO_EQUITY_HIGH:
            score -= 15
            parts.append(f"高杠杆（D/E {de:.1f}），财务风险偏高")
        else:
            parts.append(f"杠杆适中（D/E {de:.1f}）")

    if cr is not None:
        if cr >= CURRENT_RATIO_SAFE:
            score += 5
            parts.append(f"流动性充裕（流动比率{cr:.1f}）")
        elif cr < 1.0:
            score -= 10
            parts.append(f"流动性存隐忧（流动比率{cr:.1f}）")

    if not parts:
        parts.append("资产负债表数据不足")

    return {"score": _clamp(score), "summary": ". ".join(parts) + "."}


def score_valuation(data: dict) -> dict:
    """Score valuation: PE, PS, and whether growth justifies premium."""
    score = 50
    parts = []

    pe = data.get("pe_forward") or data.get("pe_trailing")
    ps = data.get("ps_ratio")
    rg = data.get("revenue_growth")
    peg = data.get("peg_ratio")

    if pe is not None:
        if pe < 0:
            score -= 5
            parts.append("PE为负（尚未盈利）")
        elif pe <= PE_CHEAP:
            score += 25
            parts.append(f"PE为{pe:.0f}，估值具有吸引力")
        elif pe <= PE_FAIR:
            score += 10
            parts.append(f"PE为{pe:.0f}，估值合理")
        elif pe <= PE_EXPENSIVE:
            score -= 5
            parts.append(f"PE为{pe:.0f}，估值偏高")
        else:
            score -= 15
            parts.append(f"PE为{pe:.0f}，估值昂贵，需要高增长支撑")

    if ps is not None:
        if ps <= PS_CHEAP:
            score += 10
            parts.append(f"PS为{ps:.1f}，合理")
        elif ps <= PS_FAIR:
            score += 0
        elif ps > PS_EXPENSIVE:
            score -= 10
            parts.append(f"PS为{ps:.0f}，营收乘数偏高")

    # Growth-adjusted valuation
    if peg is not None and peg > 0:
        if peg < 1.0:
            score += 10
            parts.append(f"PEG为{peg:.1f}，增长可支撑估值")
        elif peg > 2.0 and pe and pe > PE_FAIR:
            # Only penalize high PEG when PE is also elevated
            # Low PE + high PEG = mature company, not a problem
            score -= 5
            parts.append(f"PEG为{peg:.1f}，增长或难以支撑当前股价")
    elif pe and pe > PE_FAIR and rg and rg < 10:
        score -= 5
        parts.append("高估值配低增长，基本面存在错配风险")

    if not parts:
        parts.append("估值数据不足")

    return {"score": _clamp(score), "summary": ". ".join(parts) + "."}


# ═══════════════════════════════════════════════════════════
# Catalysts & Risks (qualitative, from data signals)
# ═══════════════════════════════════════════════════════════

def extract_catalysts_and_risks(data: dict) -> tuple[list[str], list[str]]:
    """Extract potential catalysts and risks from the data."""
    catalysts = []
    risks = []

    rg = data.get("revenue_growth")
    eg = data.get("earnings_growth")
    fcf = data.get("free_cash_flow")
    rec = data.get("recommendation")
    target = data.get("target_mean")
    nm = data.get("net_margin")
    de = data.get("debt_to_equity")
    pe = data.get("pe_forward") or data.get("pe_trailing")

    if rg and rg >= 20:
        catalysts.append(f"营收强劲增长（同比{rg:.0f}%），有望推动估值重估")
    if eg and eg >= 25:
        catalysts.append(f"盈利加速增长（增速{eg:.0f}%）")
    if fcf and fcf > 0:
        catalysts.append("自由现金流为正，可支持回购或再投资")
    if rec and rec in ("buy", "strong_buy"):
        n = data.get("num_analysts", "")
        catalysts.append(f"分析师共识：{rec}" + (f"（{n}位分析师）" if n else ""))
    if target and data.get("market_cap"):
        # Can't easily compare target to price without price, so skip

        pass

    if rg and rg < 0:
        risks.append(f"营收下滑（同比{rg:.0f}%）")
    if nm and nm < 0:
        risks.append(f"当前仍亏损（净利润率{nm:.0f}%）")
    if de and de > DEBT_TO_EQUITY_HIGH:
        risks.append(f"高杠杆（D/E {de:.1f}）")
    if pe and pe > PE_EXPENSIVE:
        risks.append(f"估值偏高（PE {pe:.0f}），对业绩不及预期较敏感")
    if fcf and fcf < 0:
        risks.append("自由现金流为负，可能需要外部融资")

    return catalysts, risks


# ═══════════════════════════════════════════════════════════
# Final Summary Builder
# ═══════════════════════════════════════════════════════════

def _build_final_summary(pillars: dict, score: float, rating: str, data: dict) -> str:
    """Generate a specific, non-generic summary."""
    parts = []

    # Lead with the most notable finding
    best_pillar = max(pillars, key=lambda k: pillars[k]["score"])
    worst_pillar = min(pillars, key=lambda k: pillars[k]["score"])

    pillar_names = {
        "businessQuality": "业务质量",
        "growthQuality": "成长性",
        "profitability": "盈利能力",
        "cashFlow": "现金流",
        "balanceSheet": "资产负债表",
        "valuation": "估值",
    }

    if pillars[best_pillar]["score"] >= 70:
        parts.append(f"最强维度为{pillar_names[best_pillar]}（评分{pillars[best_pillar]['score']:.0f}）")

    if pillars[worst_pillar]["score"] < 40:
        parts.append(f"最弱维度为{pillar_names[worst_pillar]}（评分{pillars[worst_pillar]['score']:.0f}）")

    # Growth vs valuation tension
    gs = pillars.get("growthQuality", {}).get("score", 50)
    vs = pillars.get("valuation", {}).get("score", 50)
    if gs >= 70 and vs >= 60:
        parts.append("成长强劲且估值合理，基本面配置有利")
    elif gs >= 70 and vs < 40:
        parts.append("成长强劲但估值偏贵，关注合适买入时机")
    elif gs < 40 and vs >= 70:
        parts.append("估值便宜但成长偏弱，警惕价值陷阱")
    elif gs < 40 and vs < 40:
        parts.append("成长疲弱且估值偏贵，基本面需谨慎")

    # Cash flow vs profitability
    cs = pillars.get("cashFlow", {}).get("score", 50)
    ps = pillars.get("profitability", {}).get("score", 50)
    if cs >= 70 and ps < 45:
        parts.append("尽管账面亏损，现金生成能力依然健康")
    elif cs < 40 and ps >= 60:
        parts.append("账面盈利未能充分转化为现金，质量存疑")

    if not parts:
        parts.append(f"综合基本面评级：{rating}（{score:.0f}/100）")

    return "。".join(parts) + f"。综合评级：{rating}（{score:.0f}/100）。"


# ═══════════════════════════════════════════════════════════
# Main Entry Point
# ═══════════════════════════════════════════════════════════

def analyze_fundamentals(data: dict) -> dict:
    """
    Run full fundamental analysis on standardized stock data.

    Args:
        data: Dict from fetch_stock_data() or equivalent.

    Returns structured analysis with score, rating, 6 pillars,
    catalysts, risks, and summary.
    """
    ticker = data.get("ticker", "")
    name = data.get("company_name", ticker)

    if data.get("error"):
        return {
            "ticker": ticker,
            "companyName": name,
            "fundamentalScore": 0,
            "rating": "weak",
            "pillars": {k: {"score": 0, "summary": "数据不可用。"} for k in
                       ["businessQuality", "growthQuality", "profitability", "cashFlow", "balanceSheet", "valuation"]},
            "catalysts": [],
            "risks": [f"数据获取错误：{data['error']}"],
            "finalSummary": "无法分析——数据获取失败。",
        }

    bq = score_business_quality(data)
    gq = score_growth_quality(data)
    pr = score_profitability(data)
    cf = score_cash_flow(data)
    bs = score_balance_sheet(data)
    va = score_valuation(data)

    pillars = {
        "businessQuality": bq,
        "growthQuality": gq,
        "profitability": pr,
        "cashFlow": cf,
        "balanceSheet": bs,
        "valuation": va,
    }

    # Weighted score
    weight_map = {
        "businessQuality": "business_quality",
        "growthQuality": "growth_quality",
        "profitability": "profitability",
        "cashFlow": "cash_flow",
        "balanceSheet": "balance_sheet",
        "valuation": "valuation",
    }
    final_score = sum(
        pillars[k]["score"] * WEIGHTS[weight_map[k]] for k in pillars
    )
    final_score = round(_clamp(final_score), 1)
    rating = _rating(final_score)

    catalysts, risks = extract_catalysts_and_risks(data)
    summary = _build_final_summary(pillars, final_score, rating, data)

    return {
        "ticker": ticker,
        "companyName": name,
        "fundamentalScore": final_score,
        "rating": rating,
        "pillars": pillars,
        "catalysts": catalysts,
        "risks": risks,
        "finalSummary": summary,
    }
