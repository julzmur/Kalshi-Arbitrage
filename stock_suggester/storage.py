"""
Simple JSON-file persistence for suggestion history, weights, and AI insights.
"""

import json
import os
from datetime import datetime
from typing import Any

from config import DATA_DIR, SUGGESTIONS_FILE, WEIGHTS_FILE, AI_INSIGHTS_FILE, DEFAULT_WEIGHTS


def _ensure_dir():
    os.makedirs(DATA_DIR, exist_ok=True)


def load_weights() -> dict:
    _ensure_dir()
    if os.path.exists(WEIGHTS_FILE):
        try:
            with open(WEIGHTS_FILE) as f:
                return json.load(f)
        except Exception:
            pass
    return DEFAULT_WEIGHTS.copy()


def save_weights(weights: dict):
    _ensure_dir()
    with open(WEIGHTS_FILE, "w") as f:
        json.dump(weights, f, indent=2)


def load_suggestions_history() -> list:
    _ensure_dir()
    if os.path.exists(SUGGESTIONS_FILE):
        try:
            with open(SUGGESTIONS_FILE) as f:
                return json.load(f)
        except Exception:
            pass
    return []


def append_suggestions(suggestions: list[dict], scan_id: str):
    """Append a new scan batch to the history file."""
    _ensure_dir()
    history = load_suggestions_history()
    history.append({
        "scan_id": scan_id,
        "timestamp": datetime.utcnow().isoformat(),
        "suggestions": suggestions,
    })
    # Keep last 500 scan batches
    if len(history) > 500:
        history = history[-500:]
    with open(SUGGESTIONS_FILE, "w") as f:
        json.dump(history, f, indent=2)


def load_ai_insights() -> list:
    _ensure_dir()
    if os.path.exists(AI_INSIGHTS_FILE):
        try:
            with open(AI_INSIGHTS_FILE) as f:
                return json.load(f)
        except Exception:
            pass
    return []


def append_ai_insight(insight: dict):
    _ensure_dir()
    insights = load_ai_insights()
    insights.append({
        "timestamp": datetime.utcnow().isoformat(),
        **insight,
    })
    if len(insights) > 100:
        insights = insights[-100:]
    with open(AI_INSIGHTS_FILE, "w") as f:
        json.dump(insights, f, indent=2)
