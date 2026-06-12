"""
Investment research writer — generates full AI-powered research reports.

For each stock, it:
1. Gathers fundamentals from yfinance (via fundamentals.py)
2. Fetches recent news/web context if possible
3. Calls Claude to write a structured 10-year investment thesis with:
   - Buy/Hold/Sell rating and target price
   - Fundamentals breakdown
   - Cash flow assessment
   - Business model & profitability analysis
   - 10-year investment thesis
   - Key risks
"""

import json
import logging
import os
from datetime import datetime
from typing import Optional

import anthropic

from config import ANTHROPIC_API_KEY, DATA_DIR
from fundamentals import fetch_fundamentals

logger = logging.getLogger(__name__)

REPORTS_DIR = os.path.join(DATA_DIR, "reports")
_client: Optional[anthropic.Anthropic] = None


def _get_client() -> Optional[anthropic.Anthropic]:
    global _client
    if _client is None and ANTHROPIC_API_KEY:
        _client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    return _client


def _report_path(ticker: str) -> str:
    os.makedirs(REPORTS_DIR, exist_ok=True)
    return os.path.join(REPORTS_DIR, f"{ticker.upper()}.json")


def load_cached_report(ticker: str) -> Optional[dict]:
    path = _report_path(ticker)
    if not os.path.exists(path):
        return None
    try:
        with open(path) as f:
            return json.load(f)
    except Exception:
        return None


def _save_report(ticker: str, report: dict):
    path = _report_path(ticker)
    with open(path, "w") as f:
        json.dump(report, f, indent=2)


def _format_fundamentals_for_prompt(data: dict) -> str:
    """Format the fundamentals dict into a compact text block for the prompt."""
    lines = []
    b = data.get("business", {})
    v = data.get("valuation", {})
    inc = data.get("income_statement", {})
    bal = data.get("balance_sheet", {})
    cf = data.get("cash_flows", {})
    ph = data.get("price_history", {})

    lines.append(f"Company: {b.get('name', data['ticker'])} ({data['ticker']})")
    lines.append(f"Sector: {b.get('sector')} | Industry: {b.get('industry')} | Exchange: {b.get('exchange')}")
    lines.append(f"Employees: {b.get('employees', 'N/A')}")
    lines.append(f"\nBusiness Description:\n{b.get('description', 'N/A')}")

    lines.append(f"\n--- VALUATION ---")
    lines.append(f"Current Price: ${v.get('current_price', 'N/A')}")
    lines.append(f"Market Cap: ${v.get('market_cap_b', 'N/A')}B | EV: ${v.get('enterprise_value_b', 'N/A')}B")
    lines.append(f"P/E (Trailing): {v.get('pe_trailing', 'N/A')} | P/E (Forward): {v.get('pe_forward', 'N/A')}")
    lines.append(f"P/B: {v.get('pb_ratio', 'N/A')} | P/S: {v.get('ps_ratio', 'N/A')} | PEG: {v.get('peg_ratio', 'N/A')}")
    lines.append(f"EV/EBITDA: {v.get('ev_ebitda', 'N/A')} | EV/Revenue: {v.get('ev_revenue', 'N/A')}")
    lines.append(f"Dividend Yield: {v.get('dividend_yield', 'N/A')}% | Beta: {v.get('beta', 'N/A')}")
    lines.append(f"52W High: ${v.get('52w_high', 'N/A')} | 52W Low: ${v.get('52w_low', 'N/A')}")
    lines.append(f"Analyst Target: ${b.get('analyst_target_price', 'N/A')} ({b.get('analyst_recommendation', 'N/A')}, n={b.get('analyst_count', 'N/A')})")

    lines.append(f"\n--- INCOME STATEMENT (TTM) ---")
    lines.append(f"Revenue: ${inc.get('revenue_b', 'N/A')}B")
    lines.append(f"Gross Margin: {inc.get('gross_margin_pct', 'N/A')}%")
    lines.append(f"Operating Margin: {inc.get('operating_margin_pct', 'N/A')}%")
    lines.append(f"Net Margin: {inc.get('net_margin_pct', 'N/A')}%")
    lines.append(f"EBITDA: ${round(inc.get('ebitda', 0) / 1e9, 2) if inc.get('ebitda') else 'N/A'}B | EBITDA Margin: {inc.get('ebitda_margin_pct', 'N/A')}%")
    lines.append(f"EPS (Trailing): ${inc.get('eps_trailing', 'N/A')} | EPS (Forward): ${inc.get('eps_forward', 'N/A')}")
    lines.append(f"Revenue Growth (1Y): {inc.get('revenue_growth_1y_pct', 'N/A') and round(inc['revenue_growth_1y_pct'], 1)}%")
    lines.append(f"Revenue CAGR (3Y): {inc.get('revenue_growth_3y_cagr_pct', 'N/A') and round(inc['revenue_growth_3y_cagr_pct'], 1)}%")
    lines.append(f"Earnings Growth (YoY): {inc.get('earnings_growth_yoy_pct', 'N/A')}%")

    lines.append(f"\n--- BALANCE SHEET ---")
    lines.append(f"Total Assets: ${bal.get('total_assets_b', 'N/A')}B")
    lines.append(f"Total Debt: ${bal.get('total_debt_b', 'N/A')}B | Cash: ${bal.get('cash_b', 'N/A')}B")
    lines.append(f"Total Equity: ${bal.get('total_equity_b', 'N/A')}B")
    lines.append(f"Debt/Equity: {bal.get('debt_to_equity', 'N/A')} | Current Ratio: {bal.get('current_ratio', 'N/A')}")
    lines.append(f"ROE: {bal.get('return_on_equity_pct', 'N/A')}% | ROA: {bal.get('return_on_assets_pct', 'N/A')}%")

    lines.append(f"\n--- CASH FLOWS (TTM) ---")
    lines.append(f"Operating CF: ${cf.get('operating_cf_b', 'N/A')}B")
    lines.append(f"CapEx: ${cf.get('capex_b', 'N/A')}B")
    lines.append(f"Free Cash Flow: ${cf.get('free_cash_flow_b', 'N/A')}B")
    lines.append(f"FCF Yield: {cf.get('fcf_yield_pct', 'N/A')}% | FCF Margin: {cf.get('fcf_margin_pct', 'N/A')}%")
    lines.append(f"FCF CAGR (3Y): {cf.get('fcf_growth_3y_cagr_pct', 'N/A') and round(cf['fcf_growth_3y_cagr_pct'], 1)}%")

    lines.append(f"\n--- PRICE HISTORY (10Y) ---")
    lines.append(f"10Y Return: {ph.get('10y_return_pct', 'N/A')}%")
    lines.append(f"5Y Return: {ph.get('5y_return_pct', 'N/A')}% | 3Y Return: {ph.get('3y_return_pct', 'N/A')}%")
    lines.append(f"10Y High: ${ph.get('all_time_high_period', 'N/A')} | 10Y Low: ${ph.get('all_time_low_period', 'N/A')}")

    lines.append(f"\n--- OWNERSHIP ---")
    lines.append(f"Insider %: {b.get('insider_pct', 'N/A')}% | Institution %: {b.get('institution_pct', 'N/A')}%")
    lines.append(f"Short Ratio: {b.get('short_ratio', 'N/A')} | Short % Float: {b.get('short_pct_float', 'N/A')}%")

    return "\n".join(lines)


REPORT_PROMPT_TEMPLATE = """You are a senior equity research analyst writing a comprehensive investment research report for a long-term investor with a 10-year horizon.

Here is the financial data for {ticker}:

{fundamentals_text}

Write a professional investment research report with the following EXACT sections. Be specific, quantitative, and opinionated. Do not hedge everything — make real calls.

Return your response as JSON with these exact keys:

{{
  "rating": "BUY" | "HOLD" | "SELL",
  "conviction": "HIGH" | "MEDIUM" | "LOW",
  "current_price": <number>,
  "price_target_1y": <number>,
  "price_target_10y": <number>,
  "upside_pct_1y": <number>,
  "upside_pct_10y": <number>,
  "executive_summary": "<3-4 sentence summary of the investment case>",
  "fundamentals_breakdown": "<400-600 word analysis of valuation, profitability, and financial health. Include specific numbers. Compare ratios to industry norms. Highlight strengths and weaknesses.>",
  "cash_flow_assessment": "<300-400 word analysis of cash generation quality, FCF conversion, capital allocation, and dividend/buyback policy. Is the business a cash machine or a cash burner?>",
  "business_model_assessment": "<400-500 word analysis of the business model, competitive moat, market position, and revenue quality. How sustainable is the profitability? Who are key competitors?>",
  "ten_year_thesis": "<500-700 word long-term investment thesis. Where will this company be in 10 years? What secular trends support or threaten the business? What would need to be true for the stock to 3x, 5x, or 10x? What is the realistic base case, bull case, and bear case?>",
  "key_risks": ["<risk 1>", "<risk 2>", "<risk 3>", "<risk 4>", "<risk 5>"],
  "catalysts": ["<near-term catalyst 1>", "<catalyst 2>", "<catalyst 3>"],
  "comparable_companies": ["<ticker1>", "<ticker2>", "<ticker3>"],
  "data_quality_note": "<any important caveats about missing or unusual data>"
}}"""


def generate_report(ticker: str, force_refresh: bool = False) -> Optional[dict]:
    """
    Generate or return cached research report for a ticker.
    Reports are cached for 24h. Set force_refresh=True to regenerate.
    """
    ticker = ticker.upper()

    # Check cache
    if not force_refresh:
        cached = load_cached_report(ticker)
        if cached:
            generated_at = cached.get("generated_at", "")
            if generated_at:
                age_hours = (datetime.utcnow() - datetime.fromisoformat(generated_at)).total_seconds() / 3600
                if age_hours < 24:
                    return cached

    client = _get_client()
    if client is None:
        logger.warning(f"Cannot generate report for {ticker}: no ANTHROPIC_API_KEY")
        return None

    logger.info(f"Generating research report for {ticker}...")

    # Fetch fundamentals
    fund_data = fetch_fundamentals(ticker)
    if "error" in fund_data and not fund_data.get("valuation"):
        logger.warning(f"Insufficient data for {ticker}: {fund_data.get('error')}")
        return None

    fundamentals_text = _format_fundamentals_for_prompt(fund_data)
    prompt = REPORT_PROMPT_TEMPLATE.format(
        ticker=ticker,
        fundamentals_text=fundamentals_text,
    )

    try:
        response = client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=4096,
            messages=[{"role": "user", "content": prompt}],
        )
        raw = response.content[0].text.strip()

        # Extract JSON
        if "```json" in raw:
            raw = raw.split("```json")[1].split("```")[0].strip()
        elif "```" in raw:
            raw = raw.split("```")[1].split("```")[0].strip()

        report_content = json.loads(raw)

        report = {
            "ticker": ticker,
            "generated_at": datetime.utcnow().isoformat(),
            "fundamentals": fund_data,
            **report_content,
        }

        _save_report(ticker, report)
        logger.info(f"Report saved for {ticker}: {report_content.get('rating')} at ${report_content.get('price_target_1y')}")
        return report

    except json.JSONDecodeError as e:
        logger.error(f"Report JSON parse error for {ticker}: {e}\nRaw: {raw[:500]}")
        return None
    except Exception as e:
        logger.error(f"Report generation error for {ticker}: {e}")
        return None


def list_cached_reports() -> list[dict]:
    """Return metadata for all cached reports, sorted by generated_at descending."""
    os.makedirs(REPORTS_DIR, exist_ok=True)
    reports = []
    for fname in os.listdir(REPORTS_DIR):
        if fname.endswith(".json"):
            try:
                with open(os.path.join(REPORTS_DIR, fname)) as f:
                    data = json.load(f)
                reports.append({
                    "ticker": data.get("ticker", fname[:-5]),
                    "rating": data.get("rating"),
                    "conviction": data.get("conviction"),
                    "current_price": data.get("current_price"),
                    "price_target_1y": data.get("price_target_1y"),
                    "price_target_10y": data.get("price_target_10y"),
                    "upside_pct_1y": data.get("upside_pct_1y"),
                    "upside_pct_10y": data.get("upside_pct_10y"),
                    "executive_summary": data.get("executive_summary"),
                    "generated_at": data.get("generated_at"),
                })
            except Exception:
                pass
    reports.sort(key=lambda x: x.get("generated_at", ""), reverse=True)
    return reports
