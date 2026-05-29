"""
Quote / price-performance collector stub.
Wire this up to your preferred provider (Polygon, Tiingo, Yahoo Finance, etc.)
by setting QUOTE_API_KEY and implementing _fetch_quote below.
"""

from __future__ import annotations
import logging
import os
from typing import Optional

logger = logging.getLogger(__name__)


def fetch_performance(ticker: str) -> tuple[dict, Optional[str]]:
    """
    Fetch YTD and 1Y price performance for a ticker.
    Returns (perf_dict, note). perf_dict is empty when no provider is configured.

    Expected return shape:
        {
            "ticker": str,
            "price": float,
            "ytd_pct": float,
            "one_year_pct": float,
            "as_of": str (ISO date),
        }
    """
    api_key = os.environ.get("QUOTE_API_KEY", "").strip()
    if not api_key:
        return {}, "QUOTE_API_KEY not set — skipping performance data"

    # ---------------------------------------------------------------
    # Hook: replace this block with your provider's API call.
    # Example (Polygon.io):
    #   url = f"https://api.polygon.io/v2/aggs/ticker/{ticker}/range/1/day/{start}/{end}?apiKey={api_key}"
    # ---------------------------------------------------------------
    logger.info("Quote provider not implemented for ticker %s", ticker)
    return {}, "Quote provider not implemented — set QUOTE_API_KEY and implement fetch_performance"
