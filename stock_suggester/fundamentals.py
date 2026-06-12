"""
Fetches rich fundamental data from yfinance for deep investment research.
Covers: income statement, balance sheet, cash flow, valuation ratios, growth rates.
"""

import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


def _safe(val, default=None):
    try:
        if val is None or (isinstance(val, float) and np.isnan(val)):
            return default
        return val
    except Exception:
        return default


def _pct_change(series: pd.Series, periods: int = 1) -> float | None:
    """Compute CAGR-style growth over `periods` years from an annual series."""
    try:
        clean = series.dropna()
        if len(clean) < periods + 1:
            return None
        end = float(clean.iloc[0])
        start = float(clean.iloc[periods])
        if start <= 0:
            return None
        return ((end / start) ** (1 / periods) - 1) * 100
    except Exception:
        return None


def fetch_fundamentals(ticker: str) -> dict:
    """
    Fetch comprehensive fundamental data for a ticker.
    Returns a rich dict suitable for passing to the AI research writer.
    """
    try:
        tk = yf.Ticker(ticker)
        info = tk.info or {}
        hist = tk.history(period="10y", interval="1mo", auto_adjust=True)

        # ── Price & Valuation ─────────────────────────────────────────────
        current_price = _safe(info.get("currentPrice") or info.get("regularMarketPrice"))
        market_cap = _safe(info.get("marketCap"))
        ev = _safe(info.get("enterpriseValue"))

        valuation = {
            "current_price": current_price,
            "market_cap": market_cap,
            "market_cap_b": round(market_cap / 1e9, 2) if market_cap else None,
            "enterprise_value_b": round(ev / 1e9, 2) if ev else None,
            "pe_trailing": _safe(info.get("trailingPE")),
            "pe_forward": _safe(info.get("forwardPE")),
            "pb_ratio": _safe(info.get("priceToBook")),
            "ps_ratio": _safe(info.get("priceToSalesTrailing12Months")),
            "peg_ratio": _safe(info.get("pegRatio")),
            "ev_ebitda": _safe(info.get("enterpriseToEbitda")),
            "ev_revenue": _safe(info.get("enterpriseToRevenue")),
            "dividend_yield": round(_safe(info.get("dividendYield"), 0) * 100, 2),
            "beta": _safe(info.get("beta")),
            "52w_high": _safe(info.get("fiftyTwoWeekHigh")),
            "52w_low": _safe(info.get("fiftyTwoWeekLow")),
            "50d_avg": _safe(info.get("fiftyDayAverage")),
            "200d_avg": _safe(info.get("twoHundredDayAverage")),
        }

        # ── Income Statement ──────────────────────────────────────────────
        try:
            income = tk.financials  # Annual, most recent first
        except Exception:
            income = pd.DataFrame()

        def income_val(row):
            try:
                return float(income.loc[row].iloc[0]) if row in income.index else None
            except Exception:
                return None

        revenue_series = income.loc["Total Revenue"] if "Total Revenue" in income.index else pd.Series(dtype=float)
        ebitda_series = income.loc["EBITDA"] if "EBITDA" in income.index else pd.Series(dtype=float)
        ni_series = income.loc["Net Income"] if "Net Income" in income.index else pd.Series(dtype=float)

        income_stmt = {
            "revenue_ttm": income_val("Total Revenue"),
            "revenue_b": round(income_val("Total Revenue") / 1e9, 2) if income_val("Total Revenue") else None,
            "gross_profit": income_val("Gross Profit"),
            "gross_margin_pct": round(_safe(info.get("grossMargins"), 0) * 100, 1),
            "operating_income": income_val("Operating Income"),
            "operating_margin_pct": round(_safe(info.get("operatingMargins"), 0) * 100, 1),
            "ebitda": income_val("EBITDA"),
            "ebitda_margin_pct": round(income_val("EBITDA") / income_val("Total Revenue") * 100, 1)
                if income_val("EBITDA") and income_val("Total Revenue") else None,
            "net_income": income_val("Net Income"),
            "net_margin_pct": round(_safe(info.get("profitMargins"), 0) * 100, 1),
            "eps_trailing": _safe(info.get("trailingEps")),
            "eps_forward": _safe(info.get("forwardEps")),
            "revenue_growth_1y_pct": _pct_change(revenue_series, 1),
            "revenue_growth_3y_cagr_pct": _pct_change(revenue_series, 3),
            "earnings_growth_yoy_pct": round(_safe(info.get("earningsGrowth"), 0) * 100, 1),
        }

        # ── Balance Sheet ─────────────────────────────────────────────────
        try:
            balance = tk.balance_sheet
        except Exception:
            balance = pd.DataFrame()

        def bal_val(row):
            try:
                return float(balance.loc[row].iloc[0]) if row in balance.index else None
            except Exception:
                return None

        total_assets = bal_val("Total Assets")
        total_debt = bal_val("Total Debt") or bal_val("Long Term Debt")
        total_equity = bal_val("Stockholders Equity") or bal_val("Total Stockholder Equity")
        cash = bal_val("Cash And Cash Equivalents") or bal_val("Cash")

        balance_sheet = {
            "total_assets_b": round(total_assets / 1e9, 2) if total_assets else None,
            "total_debt_b": round(total_debt / 1e9, 2) if total_debt else None,
            "total_equity_b": round(total_equity / 1e9, 2) if total_equity else None,
            "cash_b": round(cash / 1e9, 2) if cash else None,
            "debt_to_equity": round(total_debt / total_equity, 2) if total_debt and total_equity and total_equity > 0 else None,
            "current_ratio": _safe(info.get("currentRatio")),
            "quick_ratio": _safe(info.get("quickRatio")),
            "return_on_equity_pct": round(_safe(info.get("returnOnEquity"), 0) * 100, 1),
            "return_on_assets_pct": round(_safe(info.get("returnOnAssets"), 0) * 100, 1),
            "return_on_invested_capital_pct": _safe(info.get("returnOnCapital")),
        }

        # ── Cash Flow ─────────────────────────────────────────────────────
        try:
            cashflow = tk.cashflow
        except Exception:
            cashflow = pd.DataFrame()

        def cf_val(row):
            try:
                return float(cashflow.loc[row].iloc[0]) if row in cashflow.index else None
            except Exception:
                return None

        operating_cf = cf_val("Operating Cash Flow") or cf_val("Total Cash From Operating Activities")
        capex = cf_val("Capital Expenditure") or cf_val("Capital Expenditures")
        fcf = (operating_cf + capex) if operating_cf and capex else None  # capex is typically negative

        fcf_series = None
        if "Operating Cash Flow" in cashflow.index and "Capital Expenditure" in cashflow.index:
            try:
                fcf_series = cashflow.loc["Operating Cash Flow"] + cashflow.loc["Capital Expenditure"]
            except Exception:
                pass

        cash_flows = {
            "operating_cf_b": round(operating_cf / 1e9, 2) if operating_cf else None,
            "capex_b": round(capex / 1e9, 2) if capex else None,
            "free_cash_flow_b": round(fcf / 1e9, 2) if fcf else None,
            "fcf_yield_pct": round(fcf / market_cap * 100, 2) if fcf and market_cap else None,
            "fcf_margin_pct": round(fcf / income_val("Total Revenue") * 100, 1)
                if fcf and income_val("Total Revenue") else None,
            "fcf_growth_3y_cagr_pct": _pct_change(fcf_series, 3) if fcf_series is not None else None,
        }

        # ── Business Info ─────────────────────────────────────────────────
        business = {
            "name": _safe(info.get("longName") or info.get("shortName"), ticker),
            "sector": _safe(info.get("sector"), "Unknown"),
            "industry": _safe(info.get("industry"), "Unknown"),
            "country": _safe(info.get("country"), "Unknown"),
            "employees": _safe(info.get("fullTimeEmployees")),
            "description": (_safe(info.get("longBusinessSummary"), "") or "")[:1500],
            "website": _safe(info.get("website"), ""),
            "exchange": _safe(info.get("exchange"), ""),
            "analyst_target_price": _safe(info.get("targetMeanPrice")),
            "analyst_recommendation": _safe(info.get("recommendationKey"), ""),
            "analyst_count": _safe(info.get("numberOfAnalystOpinions")),
            "short_ratio": _safe(info.get("shortRatio")),
            "short_pct_float": round(_safe(info.get("shortPercentOfFloat"), 0) * 100, 1),
            "insider_pct": round(_safe(info.get("heldPercentInsiders"), 0) * 100, 1),
            "institution_pct": round(_safe(info.get("heldPercentInstitutions"), 0) * 100, 1),
        }

        # ── 10-Year Price History summary ─────────────────────────────────
        price_history = {}
        if not hist.empty:
            price_history = {
                "start_price": round(float(hist["Close"].iloc[0]), 2),
                "current_price": round(float(hist["Close"].iloc[-1]), 2),
                "10y_return_pct": round((float(hist["Close"].iloc[-1]) / float(hist["Close"].iloc[0]) - 1) * 100, 1),
                "5y_return_pct": round((float(hist["Close"].iloc[-1]) / float(hist["Close"].iloc[max(-60, -len(hist))]) - 1) * 100, 1) if len(hist) >= 60 else None,
                "3y_return_pct": round((float(hist["Close"].iloc[-1]) / float(hist["Close"].iloc[max(-36, -len(hist))]) - 1) * 100, 1) if len(hist) >= 36 else None,
                "all_time_high_period": round(float(hist["High"].max()), 2),
                "all_time_low_period": round(float(hist["Low"].min()), 2),
            }

        return {
            "ticker": ticker,
            "fetched_at": datetime.utcnow().isoformat(),
            "valuation": valuation,
            "income_statement": income_stmt,
            "balance_sheet": balance_sheet,
            "cash_flows": cash_flows,
            "business": business,
            "price_history": price_history,
        }

    except Exception as e:
        logger.error(f"Fundamentals fetch error for {ticker}: {e}")
        return {"ticker": ticker, "error": str(e), "fetched_at": datetime.utcnow().isoformat()}
