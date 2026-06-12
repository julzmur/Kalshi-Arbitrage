"""
Self-improving AI research loop powered by Claude.

Every AI_IMPROVEMENT_INTERVAL_HOURS, this module:
1. Looks at past suggestions that are >= 30 days old
2. Fetches their current prices to measure outcomes
3. Asks Claude to analyze what worked and suggest improved scoring parameters
4. Saves the new weights and the AI's reasoning
"""

import json
import logging
from datetime import datetime, timedelta
from typing import Optional

import anthropic

from config import ANTHROPIC_API_KEY, AI_IMPROVEMENT_INTERVAL_HOURS
from storage import load_suggestions_history, load_weights, save_weights, append_ai_insight

logger = logging.getLogger(__name__)

_client: Optional[anthropic.Anthropic] = None


def _get_client() -> Optional[anthropic.Anthropic]:
    global _client
    if _client is None and ANTHROPIC_API_KEY:
        _client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    return _client


def _fetch_current_prices(tickers: list[str]) -> dict[str, float]:
    """Fetch current prices for a list of tickers using yfinance."""
    import yfinance as yf
    prices = {}
    try:
        data = yf.download(tickers, period="1d", auto_adjust=True, progress=False)
        if "Close" in data.columns:
            for t in tickers:
                try:
                    prices[t] = float(data["Close"][t].iloc[-1])
                except Exception:
                    pass
        elif not data.empty:
            # Single ticker case — yfinance returns flat dataframe
            prices[tickers[0]] = float(data["Close"].iloc[-1])
    except Exception as e:
        logger.warning(f"Price fetch error: {e}")
    return prices


def _build_outcome_table(history: list, min_age_days: int = 30) -> list[dict]:
    """
    Build a table of suggestion outcomes for mature suggestions (>= min_age_days old).
    Fetches current prices to compute actual returns.
    """
    cutoff = datetime.utcnow() - timedelta(days=min_age_days)
    mature_batches = [b for b in history if datetime.fromisoformat(b["timestamp"]) < cutoff]

    if not mature_batches:
        return []

    # Collect all tickers from mature batches
    ticker_entry_prices: dict[str, list[float]] = {}
    for batch in mature_batches[-20:]:  # Last 20 mature batches max
        for s in batch.get("suggestions", [])[:20]:  # Top 20 suggestions per batch
            t = s["ticker"]
            p = s.get("current_price", 0)
            if t and p:
                ticker_entry_prices.setdefault(t, []).append(p)

    if not ticker_entry_prices:
        return []

    current_prices = _fetch_current_prices(list(ticker_entry_prices.keys()))

    outcomes = []
    for ticker, entry_prices in ticker_entry_prices.items():
        avg_entry = sum(entry_prices) / len(entry_prices)
        current = current_prices.get(ticker)
        if current and avg_entry > 0:
            ret_pct = (current - avg_entry) / avg_entry * 100
            outcomes.append({
                "ticker": ticker,
                "avg_entry_price": round(avg_entry, 2),
                "current_price": round(current, 2),
                "return_pct": round(ret_pct, 2),
            })

    outcomes.sort(key=lambda x: x["return_pct"], reverse=True)
    return outcomes


def run_ai_improvement() -> Optional[dict]:
    """
    Run one AI improvement cycle. Returns the insight dict or None if skipped.
    """
    client = _get_client()
    if client is None:
        logger.info("Skipping AI improvement: no ANTHROPIC_API_KEY configured")
        return None

    history = load_suggestions_history()
    if len(history) < 3:
        logger.info("Not enough history yet for AI improvement (need >= 3 scans)")
        return None

    outcomes = _build_outcome_table(history, min_age_days=30)
    current_weights = load_weights()

    # Even without 30-day outcomes, we can analyze recent suggestions for quality
    recent_batches = history[-5:]
    recent_suggestions = []
    for batch in recent_batches:
        recent_suggestions.extend(batch.get("suggestions", [])[:10])

    outcomes_text = json.dumps(outcomes[:30], indent=2) if outcomes else "Not yet available (suggestions < 30 days old)"
    recent_text = json.dumps(recent_suggestions[:20], indent=2)
    weights_text = json.dumps(current_weights, indent=2)

    prompt = f"""You are analyzing a stock buy-signal system that identifies stocks trading near their historical lows.

The system scores each stock using:
- score_1y: how close to 1-year low (0-1, higher = closer)
- score_6m: how close to 6-month low (0-1, higher = closer)
- score_1m: how close to 1-month low (0-1, higher = closer)
- composite_score = w_1y * score_1y + w_6m * score_6m + w_1m * score_1m

Current scoring weights:
{weights_text}

Past suggestion outcomes (returns measured ~30 days later):
{outcomes_text}

Recent top suggestions (last 5 scans):
{recent_text}

Your task:
1. Analyze which types of stocks / scoring patterns led to positive returns
2. Identify any patterns among the losers
3. Suggest improved scoring weights and threshold settings
4. Provide 3-5 actionable research insights about what to look for

Respond with valid JSON in exactly this format:
{{
  "recommended_weights": {{
    "1y": <float 0-1>,
    "6m": <float 0-1>,
    "1m": <float 0-1>,
    "threshold_pct": <float, e.g. 0.03 for 3%>,
    "min_composite_score": <float 0-1>
  }},
  "insights": [
    "insight 1",
    "insight 2",
    "insight 3"
  ],
  "reasoning": "<brief explanation of weight changes>"
}}

The weights (1y + 6m + 1m) should sum to 1.0."""

    try:
        response = client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=1024,
            messages=[{"role": "user", "content": prompt}],
        )
        raw = response.content[0].text.strip()

        # Extract JSON from response
        if "```json" in raw:
            raw = raw.split("```json")[1].split("```")[0].strip()
        elif "```" in raw:
            raw = raw.split("```")[1].split("```")[0].strip()

        parsed = json.loads(raw)

        # Validate and normalize weights
        new_weights_raw = parsed.get("recommended_weights", {})
        w1y = float(new_weights_raw.get("1y", current_weights["1y"]))
        w6m = float(new_weights_raw.get("6m", current_weights["6m"]))
        w1m = float(new_weights_raw.get("1m", current_weights["1m"]))
        total = w1y + w6m + w1m
        if total > 0:
            w1y, w6m, w1m = w1y / total, w6m / total, w1m / total

        new_weights = {
            "1y": round(w1y, 3),
            "6m": round(w6m, 3),
            "1m": round(w1m, 3),
            "threshold_pct": float(new_weights_raw.get("threshold_pct", current_weights["threshold_pct"])),
            "min_composite_score": float(new_weights_raw.get("min_composite_score", current_weights["min_composite_score"])),
        }

        save_weights(new_weights)

        insight = {
            "previous_weights": current_weights,
            "new_weights": new_weights,
            "insights": parsed.get("insights", []),
            "reasoning": parsed.get("reasoning", ""),
            "outcomes_analyzed": len(outcomes),
        }
        append_ai_insight(insight)
        logger.info(f"AI improvement complete. New weights: {new_weights}")
        return insight

    except json.JSONDecodeError as e:
        logger.error(f"AI response was not valid JSON: {e}")
        return None
    except Exception as e:
        logger.error(f"AI improvement error: {e}")
        return None
