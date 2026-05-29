"""
Portfolio analytics engine for SEC 13F holdings data.
Pure Python, no external dependencies.
Computes HHI concentration, Q-o-Q changes, top-N weights, cross-fund overlap.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Holding:
    cusip: str
    name: str
    value: int            # $thousands as reported in 13F
    shares: int
    option_type: Optional[str] = None   # 'Call', 'Put', or None (common stock)
    prev_value: Optional[int] = None    # prior quarter $thousands
    prev_shares: Optional[int] = None   # prior quarter shares count


@dataclass
class Portfolio:
    fund_cik: str
    fund_name: str
    period: str           # e.g. "2025-Q1"
    holdings: list[Holding] = field(default_factory=list)
    total_value: int = 0  # computed by analyze()


# ---------------------------------------------------------------------------
# Core metrics
# ---------------------------------------------------------------------------

def _compute_total(portfolio: Portfolio) -> int:
    return sum(h.value for h in portfolio.holdings)


def hhi(portfolio: Portfolio) -> float:
    """
    Herfindahl-Hirschman Index (0–10000 scale).
    10000 = single holding; lower = more diversified.
    Thresholds: <1000 low, 1000-2500 moderate, ≥2500 high concentration.
    """
    total = portfolio.total_value or _compute_total(portfolio)
    if total == 0:
        return 0.0
    return sum((h.value / total * 100) ** 2 for h in portfolio.holdings)


def concentration_label(score: float) -> str:
    if score >= 2500:
        return "High"
    if score >= 1000:
        return "Moderate"
    return "Low"


def _qoq_pct(h: Holding) -> Optional[float]:
    """Quarter-over-quarter % change in position value. None if no prior data."""
    if h.prev_value is None or h.prev_value == 0:
        return None
    return round((h.value - h.prev_value) / h.prev_value * 100, 1)


def top_n(portfolio: Portfolio, n: int = 10) -> list[dict]:
    """Top N holdings by value, ranked with weight and Q-o-Q change."""
    total = portfolio.total_value or _compute_total(portfolio)
    ranked = sorted(portfolio.holdings, key=lambda h: h.value, reverse=True)[:n]
    result = []
    for h in ranked:
        result.append({
            "name": h.name,
            "cusip": h.cusip,
            "value_thousands": h.value,
            "weight_pct": round(h.value / total * 100, 2) if total else 0.0,
            "shares": h.shares,
            "qoq_change_pct": _qoq_pct(h),
            "is_new": h.prev_shares is None,
            "option_type": h.option_type,
        })
    return result


def activity_summary(portfolio: Portfolio) -> dict:
    """New buys (no prior quarter), exits, and ≥25% moves in either direction."""
    new_buys: list[str] = []
    increases: list[dict] = []
    reductions: list[dict] = []

    for h in portfolio.holdings:
        if h.prev_shares is None:
            new_buys.append(h.name)
        else:
            pct = _qoq_pct(h)
            if pct is None:
                continue
            if pct >= 25:
                increases.append({"name": h.name, "pct": pct})
            elif pct <= -25:
                reductions.append({"name": h.name, "pct": pct})

    return {
        "new_buys": sorted(new_buys)[:10],
        "exits": [],  # populated externally by diffing against prior portfolio
        "biggest_increases": sorted(increases, key=lambda x: -x["pct"])[:5],
        "biggest_reductions": sorted(reductions, key=lambda x: x["pct"])[:5],
    }


def cross_fund_overlap(portfolios: list[Portfolio]) -> list[dict]:
    """Return positions held by 2+ tracked funds, sorted by overlap count."""
    position_funds: dict[str, list[str]] = {}
    for p in portfolios:
        for h in p.holdings:
            position_funds.setdefault(h.name, []).append(p.fund_name)
    overlaps = [
        {"name": name, "funds": funds, "count": len(funds)}
        for name, funds in position_funds.items()
        if len(funds) >= 2
    ]
    return sorted(overlaps, key=lambda x: -x["count"])


def analyze(portfolio: Portfolio) -> dict:
    """Full analytics report for one portfolio. Mutates portfolio.total_value."""
    portfolio.total_value = _compute_total(portfolio)
    score = hhi(portfolio)
    top = top_n(portfolio)
    return {
        "fund_name": portfolio.fund_name,
        "fund_cik": portfolio.fund_cik,
        "period": portfolio.period,
        "total_value_thousands": portfolio.total_value,
        "position_count": len(portfolio.holdings),
        "hhi": round(score, 1),
        "concentration": concentration_label(score),
        "top_10": top,
        "top_10_weight_pct": round(sum(h["weight_pct"] for h in top), 2),
        "activity": activity_summary(portfolio),
    }
