"""
Stock analysis engine: fetches historical price data via yfinance and
scores stocks based on proximity to their 1-month, 6-month, and 1-year lows.
"""

import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Optional
import logging

from technicals import compute_technicals

logger = logging.getLogger(__name__)


def _rsi(prices: pd.Series, period: int = 14) -> float:
    """Compute RSI from a price series."""
    delta = prices.diff()
    gain = delta.clip(lower=0).rolling(window=period).mean()
    loss = (-delta.clip(upper=0)).rolling(window=period).mean()
    rs = gain / loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    return float(rsi.iloc[-1]) if not rsi.empty else 50.0


def fetch_history(ticker: str) -> Optional[pd.DataFrame]:
    """Fetch 1 year of daily OHLCV data. Returns None on failure."""
    try:
        tk = yf.Ticker(ticker)
        hist = tk.history(period="1y", interval="1d", auto_adjust=True)
        if hist.empty or len(hist) < 5:
            return None
        return hist
    except Exception as e:
        logger.warning(f"Failed to fetch history for {ticker}: {e}")
        return None


def score_stock(ticker: str, weights: dict) -> Optional[dict]:
    """
    Analyze a stock and return a scoring dict, or None if data is unavailable.

    Scoring logic:
    - period_score = max(0, 1 - pct_above_low / threshold)
    - composite = w_1y * score_1y + w_6m * score_6m + w_1m * score_1m
    """
    hist = fetch_history(ticker)
    if hist is None:
        return None

    current_price = float(hist["Close"].iloc[-1])
    if current_price <= 0:
        return None

    threshold = weights.get("threshold_pct", 0.05)
    w_1y = weights.get("1y", 0.50)
    w_6m = weights.get("6m", 0.30)
    w_1m = weights.get("1m", 0.20)

    low_1y = float(hist["Low"].min())
    low_6m = float(hist["Low"].tail(180).min())
    low_1m = float(hist["Low"].tail(30).min())

    def pct_above(price, low):
        return (price - low) / low if low > 0 else 1.0

    def period_score(price, low, thresh):
        pct = pct_above(price, low)
        return max(0.0, 1.0 - pct / thresh)

    pct_1y = pct_above(current_price, low_1y)
    pct_6m = pct_above(current_price, low_6m)
    pct_1m = pct_above(current_price, low_1m)

    s_1y = period_score(current_price, low_1y, threshold)
    s_6m = period_score(current_price, low_6m, threshold)
    s_1m = period_score(current_price, low_1m, threshold)

    composite = w_1y * s_1y + w_6m * s_6m + w_1m * s_1m

    rsi = _rsi(hist["Close"])

    # Average daily volume (last 30 days)
    avg_volume = float(hist["Volume"].tail(30).mean())

    # 52-week high for context
    high_1y = float(hist["High"].max())
    pct_from_high = (high_1y - current_price) / high_1y

    tech = compute_technicals(hist)

    return {
        "ticker": ticker,
        "current_price": round(current_price, 2),
        "low_1m": round(low_1m, 2),
        "low_6m": round(low_6m, 2),
        "low_1y": round(low_1y, 2),
        "high_1y": round(high_1y, 2),
        "pct_above_1m": round(pct_1m * 100, 2),
        "pct_above_6m": round(pct_6m * 100, 2),
        "pct_above_1y": round(pct_1y * 100, 2),
        "pct_from_52wk_high": round(pct_from_high * 100, 2),
        "score_1m": round(s_1m, 4),
        "score_6m": round(s_6m, 4),
        "score_1y": round(s_1y, 4),
        "composite_score": round(composite, 4),
        "avg_volume": int(avg_volume),
        "is_at_1m_low": pct_1m < 0.02,
        "is_at_6m_low": pct_6m < 0.02,
        "is_at_1y_low": pct_1y < 0.02,
        "scanned_at": datetime.utcnow().isoformat(),
        # Full technicals merged in
        **tech,
    }


def scan_universe(tickers: list[str], weights: dict, min_score: float = 0.0) -> list[dict]:
    """
    Scan a list of tickers and return scored results sorted by composite score.
    Only includes stocks with composite_score >= min_score.
    """
    results = []
    failed = []

    for ticker in tickers:
        try:
            result = score_stock(ticker, weights)
            if result and result["composite_score"] >= min_score:
                results.append(result)
        except Exception as e:
            failed.append(ticker)
            logger.warning(f"Error scoring {ticker}: {e}")

    if failed:
        logger.info(f"Failed to score {len(failed)} tickers: {failed[:10]}")

    results.sort(key=lambda x: x["composite_score"], reverse=True)
    return results
