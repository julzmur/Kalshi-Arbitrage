"""
Daily sector report generator.

Runs once per day (or on demand) and produces a structured report covering:
- Broad market snapshot (SPY, QQQ, IWM, VIX)
- All 11 SPDR sector ETF performance (1D, 1W, 1M, 3M, YTD)
- Technical status per sector (trend, RSI, MACD, relative strength)
- Sector rotation signals
- Top movers / biggest losers from the scanned stock universe
- Best buy-signal stocks per sector
- Claude-written narrative analysis + outlook
"""

import json
import logging
import os
from datetime import datetime, date
from typing import Optional

import numpy as np
import pandas as pd
import yfinance as yf

from config import ANTHROPIC_API_KEY, DATA_DIR
from technicals import compute_technicals

logger = logging.getLogger(__name__)

SECTOR_DIR = os.path.join(DATA_DIR, "sector_reports")

SECTORS = {
    "XLK":  "Technology",
    "XLC":  "Communication Services",
    "XLY":  "Consumer Discretionary",
    "XLP":  "Consumer Staples",
    "XLF":  "Financials",
    "XLV":  "Healthcare",
    "XLI":  "Industrials",
    "XLB":  "Materials",
    "XLE":  "Energy",
    "XLRE": "Real Estate",
    "XLU":  "Utilities",
}

MARKET = {
    "SPY":  "S&P 500",
    "QQQ":  "Nasdaq 100",
    "IWM":  "Russell 2000",
    "DIA":  "Dow Jones",
    "^VIX": "VIX",
    "GLD":  "Gold",
    "TLT":  "20Y Treasury",
    "DXY":  "US Dollar",
}

_client = None


def _get_client():
    global _client
    import anthropic
    if _client is None and ANTHROPIC_API_KEY:
        _client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    return _client


def _report_path(report_date: str) -> str:
    os.makedirs(SECTOR_DIR, exist_ok=True)
    return os.path.join(SECTOR_DIR, f"{report_date}.json")


def load_sector_report(report_date: Optional[str] = None) -> Optional[dict]:
    if report_date is None:
        report_date = date.today().isoformat()
    path = _report_path(report_date)
    if not os.path.exists(path):
        return None
    try:
        with open(path) as f:
            return json.load(f)
    except Exception:
        return None


def list_sector_reports() -> list[str]:
    os.makedirs(SECTOR_DIR, exist_ok=True)
    files = [f[:-5] for f in sorted(os.listdir(SECTOR_DIR)) if f.endswith(".json")]
    return list(reversed(files))  # Most recent first


def _fetch_etf_data(tickers: dict) -> list[dict]:
    """Fetch price + technicals for a set of ETF tickers."""
    all_tickers = list(tickers.keys())
    results = []
    try:
        data = yf.download(all_tickers, period="1y", interval="1d", auto_adjust=True, progress=False, group_by="ticker")
    except Exception as e:
        logger.warning(f"ETF batch download failed: {e}")
        data = None

    for symbol, name in tickers.items():
        try:
            if data is not None and len(all_tickers) > 1:
                hist = data[symbol].dropna()
            else:
                tk = yf.Ticker(symbol)
                hist = tk.history(period="1y", interval="1d", auto_adjust=True)

            if hist.empty or len(hist) < 5:
                continue

            current = float(hist["Close"].iloc[-1])
            tech = compute_technicals(hist)

            # YTD return
            year_start = hist[hist.index >= f"{date.today().year}-01-01"]
            ytd_pct = round((current / float(year_start["Close"].iloc[0]) - 1) * 100, 2) if not year_start.empty else None

            results.append({
                "symbol": symbol,
                "name": name,
                "price": round(current, 2),
                "chg_1d_pct": tech.get("chg_1d_pct"),
                "chg_1w_pct": tech.get("chg_1w_pct"),
                "chg_1m_pct": tech.get("chg_1m_pct"),
                "chg_3m_pct": tech.get("chg_3m_pct"),
                "ytd_pct": ytd_pct,
                "rsi": tech.get("rsi"),
                "macd_bullish": tech.get("macd_bullish"),
                "trend": tech.get("trend"),
                "above_sma50": tech.get("above_sma50"),
                "above_sma200": tech.get("above_sma200"),
                "sma50": tech.get("sma50"),
                "sma200": tech.get("sma200"),
                "vol_ratio": tech.get("vol_ratio"),
                "bullish_signals": tech.get("bullish_signals", []),
                "bearish_signals": tech.get("bearish_signals", []),
                "signal_score": tech.get("signal_score", 0),
            })
        except Exception as e:
            logger.warning(f"Failed ETF data for {symbol}: {e}")

    return results


def _build_prompt(market_data: list, sector_data: list, top_movers: dict, report_date: str) -> str:
    def fmt(v, suffix=""):
        if v is None: return "N/A"
        return f"{'+' if float(v) >= 0 else ''}{float(v):.2f}{suffix}"

    market_lines = "\n".join(
        f"  {r['name']} ({r['symbol']}): ${r['price']} | 1D {fmt(r['chg_1d_pct'],'%')} | 1W {fmt(r['chg_1w_pct'],'%')} | 1M {fmt(r['chg_1m_pct'],'%')} | YTD {fmt(r['ytd_pct'],'%')} | RSI {r['rsi']} | Trend: {r['trend']}"
        for r in market_data
    )

    sector_ranked = sorted(sector_data, key=lambda x: (x.get("chg_1d_pct") or -99), reverse=True)
    sector_lines = "\n".join(
        f"  {i+1}. {r['name']} ({r['symbol']}): 1D {fmt(r['chg_1d_pct'],'%')} | 1W {fmt(r['chg_1w_pct'],'%')} | 1M {fmt(r['chg_1m_pct'],'%')} | YTD {fmt(r['ytd_pct'],'%')} | RSI {r['rsi']} | {'BULLISH' if r.get('macd_bullish') else 'bearish'} MACD | Trend: {r['trend']}"
        for i, r in enumerate(sector_ranked)
    )

    gainers_text = "\n".join(
        f"  {s['ticker']}: {fmt(s['chg_1d_pct'],'%')} | ${s['current_price']} | RSI {s['rsi']} | {s['trend']}"
        for s in top_movers.get("gainers", [])[:10]
    )
    losers_text = "\n".join(
        f"  {s['ticker']}: {fmt(s['chg_1d_pct'],'%')} | ${s['current_price']} | RSI {s['rsi']} | {s['trend']}"
        for s in top_movers.get("losers", [])[:10]
    )
    at_lows_text = "\n".join(
        f"  {s['ticker']}: Score {round(s['composite_score']*100)} | {'+' if (s.get('pct_above_1y') or 0) >= 0 else ''}{s.get('pct_above_1y',0):.1f}% above 1Y low | {'1Y LOW' if s.get('is_at_1y_low') else ''} {'6M LOW' if s.get('is_at_6m_low') else ''}"
        for s in top_movers.get("at_lows", [])[:15]
    )

    return f"""You are a senior market strategist writing the daily sector intelligence report for {report_date}.

BROAD MARKET:
{market_lines}

SECTOR PERFORMANCE (ranked by today's gain):
{sector_lines}

TODAY'S TOP GAINERS (from scanned universe):
{gainers_text or "No data yet"}

TODAY'S TOP LOSERS (from scanned universe):
{losers_text or "No data yet"}

STOCKS AT/NEAR PERIOD LOWS (buy signal candidates):
{at_lows_text or "No data yet"}

Write a comprehensive daily sector report as JSON with these exact keys:

{{
  "market_summary": "<3-4 sentence snapshot of today's market conditions, risk appetite, and key themes driving price action>",
  "sector_rotation": "<2-3 sentences on where money is flowing — which sectors are gaining/losing relative to the market and what that signals about investor sentiment>",
  "top_sector": "<symbol of the strongest sector today>",
  "weakest_sector": "<symbol of the weakest sector today>",
  "sector_narratives": {{
    "XLK": "<2-3 sentence technical + fundamental outlook for Technology>",
    "XLC": "<Communications>",
    "XLY": "<Consumer Discretionary>",
    "XLP": "<Consumer Staples>",
    "XLF": "<Financials>",
    "XLV": "<Healthcare>",
    "XLI": "<Industrials>",
    "XLB": "<Materials>",
    "XLE": "<Energy>",
    "XLRE": "<Real Estate>",
    "XLU": "<Utilities>"
  }},
  "actionable_insights": [
    "<specific, actionable insight 1 with a ticker or sector>",
    "<insight 2>",
    "<insight 3>",
    "<insight 4>",
    "<insight 5>"
  ],
  "risks_to_watch": [
    "<risk factor 1>",
    "<risk factor 2>",
    "<risk factor 3>"
  ],
  "overall_stance": "RISK-ON" | "RISK-OFF" | "NEUTRAL",
  "conviction": "HIGH" | "MEDIUM" | "LOW"
}}"""


def generate_sector_report(
    scan_results: list[dict],
    force: bool = False,
) -> Optional[dict]:
    """
    Generate today's sector report. Uses cached version if it exists and force=False.
    scan_results: the latest stock scan output (for movers + at-lows data).
    """
    today = date.today().isoformat()

    if not force:
        cached = load_sector_report(today)
        if cached:
            return cached

    client = _get_client()
    if client is None:
        logger.warning("Cannot generate sector report: no ANTHROPIC_API_KEY")
        return None

    logger.info("Generating daily sector report…")

    market_data = _fetch_etf_data(MARKET)
    sector_data = _fetch_etf_data(SECTORS)

    # Build movers from scan results (need technicals attached)
    gainers = sorted([s for s in scan_results if s.get("chg_1d_pct") is not None], key=lambda x: x.get("chg_1d_pct", 0), reverse=True)
    losers  = sorted([s for s in scan_results if s.get("chg_1d_pct") is not None], key=lambda x: x.get("chg_1d_pct", 0))
    at_lows = sorted([s for s in scan_results if s.get("composite_score", 0) > 0.2], key=lambda x: x.get("composite_score", 0), reverse=True)

    top_movers = {"gainers": gainers, "losers": losers, "at_lows": at_lows}
    prompt = _build_prompt(market_data, sector_data, top_movers, today)

    try:
        response = client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=3000,
            messages=[{"role": "user", "content": prompt}],
        )
        raw = response.content[0].text.strip()
        if "```json" in raw:
            raw = raw.split("```json")[1].split("```")[0].strip()
        elif "```" in raw:
            raw = raw.split("```")[1].split("```")[0].strip()

        narrative = json.loads(raw)
    except Exception as e:
        logger.error(f"Sector report AI error: {e}")
        narrative = {"market_summary": "Report generation failed.", "sector_narratives": {}}

    report = {
        "date": today,
        "generated_at": datetime.utcnow().isoformat(),
        "market": market_data,
        "sectors": sorted(sector_data, key=lambda x: (x.get("chg_1d_pct") or -99), reverse=True),
        "top_gainers": gainers[:10],
        "top_losers": losers[:10],
        "at_lows": at_lows[:15],
        **narrative,
    }

    path = _report_path(today)
    with open(path, "w") as f:
        json.dump(report, f, indent=2)

    logger.info(f"Sector report saved for {today}: stance={narrative.get('overall_stance')}")
    return report
