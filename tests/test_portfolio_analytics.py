"""
Unit tests for fund_research.portfolio_analytics.
All tests are offline — no network, no filesystem.
"""

import pytest
from fund_research.portfolio_analytics import (
    Holding,
    Portfolio,
    analyze,
    concentration_label,
    cross_fund_overlap,
    hhi,
    top_n,
    activity_summary,
)


def _portfolio(holdings_data: list[tuple], **kwargs) -> Portfolio:
    """Helper: build a Portfolio from (name, value, shares, prev_value, prev_shares) tuples."""
    p = Portfolio(fund_cik="0001", fund_name=kwargs.get("name", "Test Fund"), period="2025-Q1")
    for row in holdings_data:
        name, value, shares = row[0], row[1], row[2]
        prev_value = row[3] if len(row) > 3 else None
        prev_shares = row[4] if len(row) > 4 else None
        p.holdings.append(Holding(cusip="", name=name, value=value, shares=shares,
                                  prev_value=prev_value, prev_shares=prev_shares))
    return p


# ---------------------------------------------------------------------------
# HHI
# ---------------------------------------------------------------------------

class TestHHI:
    def test_single_holding_is_max(self):
        p = _portfolio([("AAPL", 1000, 100)])
        p.total_value = 1000
        assert hhi(p) == pytest.approx(10000.0)

    def test_two_equal_holdings(self):
        p = _portfolio([("A", 500, 50), ("B", 500, 50)])
        p.total_value = 1000
        assert hhi(p) == pytest.approx(5000.0)

    def test_ten_equal_holdings(self):
        p = _portfolio([(f"H{i}", 100, 10) for i in range(10)])
        p.total_value = 1000
        assert hhi(p) == pytest.approx(1000.0)

    def test_empty_portfolio_is_zero(self):
        p = Portfolio(fund_cik="x", fund_name="Empty", period="2025-Q1")
        assert hhi(p) == 0.0

    def test_zero_total_value_is_zero(self):
        p = _portfolio([("A", 0, 0)])
        p.total_value = 0
        assert hhi(p) == 0.0

    def test_concentrated_portfolio(self):
        # 90% in one stock → HHI close to 8100+100 = 8200
        p = _portfolio([("BIG", 900, 100), ("SMALL", 100, 10)])
        p.total_value = 1000
        score = hhi(p)
        assert score == pytest.approx(90**2 + 10**2)


# ---------------------------------------------------------------------------
# Concentration label
# ---------------------------------------------------------------------------

class TestConcentrationLabel:
    def test_high(self):
        assert concentration_label(3000) == "High"
        assert concentration_label(2500) == "High"

    def test_moderate(self):
        assert concentration_label(2499) == "Moderate"
        assert concentration_label(1000) == "Moderate"

    def test_low(self):
        assert concentration_label(999) == "Low"
        assert concentration_label(0) == "Low"


# ---------------------------------------------------------------------------
# top_n
# ---------------------------------------------------------------------------

class TestTopN:
    def test_returns_n_items(self):
        p = _portfolio([(f"H{i}", 100 - i, 10) for i in range(20)])
        p.total_value = sum(100 - i for i in range(20))
        result = top_n(p, 5)
        assert len(result) == 5

    def test_ordered_by_value_desc(self):
        p = _portfolio([("LOW", 100, 10), ("HIGH", 900, 90)])
        p.total_value = 1000
        result = top_n(p)
        assert result[0]["name"] == "HIGH"
        assert result[1]["name"] == "LOW"

    def test_weight_sums_to_100_for_full_portfolio(self):
        p = _portfolio([("A", 400, 40), ("B", 600, 60)])
        p.total_value = 1000
        result = top_n(p)
        total_weight = sum(r["weight_pct"] for r in result)
        assert total_weight == pytest.approx(100.0)

    def test_new_flag_set_when_no_prev_shares(self):
        p = _portfolio([("NEW", 500, 50, None, None)])
        p.total_value = 500
        result = top_n(p)
        assert result[0]["is_new"] is True

    def test_new_flag_false_when_prev_shares_set(self):
        p = _portfolio([("OLD", 500, 50, 400, 40)])
        p.total_value = 500
        result = top_n(p)
        assert result[0]["is_new"] is False

    def test_qoq_change_pct_computed(self):
        p = _portfolio([("X", 200, 20, 100, 10)])
        p.total_value = 200
        result = top_n(p)
        assert result[0]["qoq_change_pct"] == pytest.approx(100.0)

    def test_qoq_none_for_new_position(self):
        p = _portfolio([("NEW", 200, 20)])
        p.total_value = 200
        result = top_n(p)
        assert result[0]["qoq_change_pct"] is None

    def test_handles_fewer_than_n(self):
        p = _portfolio([("A", 100, 10)])
        p.total_value = 100
        result = top_n(p, n=10)
        assert len(result) == 1


# ---------------------------------------------------------------------------
# activity_summary
# ---------------------------------------------------------------------------

class TestActivitySummary:
    def test_new_buy_detected(self):
        p = _portfolio([("NEWCO", 500, 50)])
        result = activity_summary(p)
        assert "NEWCO" in result["new_buys"]

    def test_existing_position_not_new_buy(self):
        p = _portfolio([("OLD", 500, 50, 400, 40)])
        result = activity_summary(p)
        assert result["new_buys"] == []

    def test_increase_threshold_25pct(self):
        p = _portfolio([("UP", 200, 20, 100, 10)])  # +100%
        result = activity_summary(p)
        assert result["biggest_increases"][0]["name"] == "UP"

    def test_below_increase_threshold_excluded(self):
        p = _portfolio([("FLAT", 110, 11, 100, 10)])  # +10% < 25% threshold
        result = activity_summary(p)
        assert result["biggest_increases"] == []

    def test_reduction_threshold_minus_25pct(self):
        p = _portfolio([("DOWN", 50, 5, 100, 10)])  # -50%
        result = activity_summary(p)
        assert result["biggest_reductions"][0]["name"] == "DOWN"

    def test_increases_sorted_desc(self):
        p = _portfolio([
            ("A", 200, 20, 100, 10),  # +100%
            ("B", 150, 15, 100, 10),  # +50%
        ])
        result = activity_summary(p)
        assert result["biggest_increases"][0]["name"] == "A"

    def test_reductions_sorted_asc(self):
        p = _portfolio([
            ("A", 25, 5, 100, 10),   # -75%
            ("B", 50, 5, 100, 10),   # -50%
        ])
        result = activity_summary(p)
        assert result["biggest_reductions"][0]["name"] == "A"


# ---------------------------------------------------------------------------
# cross_fund_overlap
# ---------------------------------------------------------------------------

class TestCrossFundOverlap:
    def test_shared_position_detected(self):
        p1 = _portfolio([("AAPL", 500, 50)], name="Fund A")
        p1.total_value = 500
        p2 = _portfolio([("AAPL", 300, 30)], name="Fund B")
        p2.total_value = 300
        overlaps = cross_fund_overlap([p1, p2])
        assert len(overlaps) == 1
        assert overlaps[0]["name"] == "AAPL"
        assert set(overlaps[0]["funds"]) == {"Fund A", "Fund B"}

    def test_single_fund_no_overlap(self):
        p1 = _portfolio([("AAPL", 500, 50)], name="Fund A")
        overlaps = cross_fund_overlap([p1])
        assert overlaps == []

    def test_disjoint_portfolios_no_overlap(self):
        p1 = _portfolio([("AAPL", 500, 50)], name="Fund A")
        p2 = _portfolio([("GOOG", 300, 30)], name="Fund B")
        overlaps = cross_fund_overlap([p1, p2])
        assert overlaps == []

    def test_sorted_by_count_desc(self):
        p1 = _portfolio([("AAPL", 100, 10), ("MSFT", 100, 10)], name="F1")
        p2 = _portfolio([("AAPL", 100, 10), ("MSFT", 100, 10)], name="F2")
        p3 = _portfolio([("AAPL", 100, 10)], name="F3")
        # AAPL held by 3 funds, MSFT by 2
        overlaps = cross_fund_overlap([p1, p2, p3])
        assert overlaps[0]["name"] == "AAPL"
        assert overlaps[0]["count"] == 3


# ---------------------------------------------------------------------------
# analyze (integration)
# ---------------------------------------------------------------------------

class TestAnalyze:
    def test_basic_fields_present(self):
        p = _portfolio([("AAPL", 700, 70, 600, 60), ("MSFT", 300, 30, 300, 30)])
        result = analyze(p)
        assert result["fund_name"] == "Test Fund"
        assert result["fund_cik"] == "0001"
        assert result["position_count"] == 2
        assert result["total_value_thousands"] == 1000
        assert "hhi" in result
        assert "concentration" in result
        assert "top_10" in result
        assert "activity" in result

    def test_total_value_computed(self):
        p = _portfolio([("A", 400, 40), ("B", 600, 60)])
        result = analyze(p)
        assert result["total_value_thousands"] == 1000

    def test_top_10_weight_matches_sum(self):
        p = _portfolio([(f"H{i}", 100, 10) for i in range(5)])
        result = analyze(p)
        manual_sum = sum(h["weight_pct"] for h in result["top_10"])
        assert result["top_10_weight_pct"] == pytest.approx(manual_sum, abs=0.1)

    def test_single_holding_is_high_concentration(self):
        p = _portfolio([("ONLY", 1000, 100)])
        result = analyze(p)
        assert result["hhi"] == pytest.approx(10000.0)
        assert result["concentration"] == "High"
