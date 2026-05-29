"""
News collector — NewsAPI (free tier, requires NEWS_API_KEY env var).
Returns empty list and logs a note when the key is absent or the request fails.
"""

from __future__ import annotations
import json
import logging
import os
import urllib.parse
import urllib.request
from typing import Optional

logger = logging.getLogger(__name__)

_BASE = "https://newsapi.org/v2/everything"


def fetch_news(query: str, max_results: int = 10) -> tuple[list[dict], Optional[str]]:
    """
    Search NewsAPI for recent articles about `query`.
    Returns (articles, note) where note is None on success or an error string.
    Articles: [{"title": str, "url": str, "publishedAt": str, "source": str}]
    """
    api_key = os.environ.get("NEWS_API_KEY", "").strip()
    if not api_key:
        return [], "NEWS_API_KEY not set — skipping news collector"

    params = urllib.parse.urlencode({
        "q": query,
        "sortBy": "publishedAt",
        "pageSize": max_results,
        "language": "en",
        "apiKey": api_key,
    })
    url = f"{_BASE}?{params}"

    try:
        req = urllib.request.Request(url, headers={"User-Agent": "fund-research/1.0"})
        with urllib.request.urlopen(req, timeout=10) as r:
            data = json.loads(r.read())
    except Exception as exc:
        return [], f"NewsAPI request failed: {exc}"

    if data.get("status") != "ok":
        return [], f"NewsAPI error: {data.get('message', 'unknown')}"

    articles = [
        {
            "title": a.get("title", ""),
            "url": a.get("url", ""),
            "published_at": a.get("publishedAt", ""),
            "source": a.get("source", {}).get("name", ""),
        }
        for a in data.get("articles", [])
        if a.get("title") and "[Removed]" not in a.get("title", "")
    ]
    return articles[:max_results], None
