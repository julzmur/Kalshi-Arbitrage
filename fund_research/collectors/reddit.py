"""
Reddit collector — uses the public JSON API (no auth required).
Searches r/investing, r/SecurityAnalysis, r/ValueInvesting, r/hedgefund,
r/stocks, and r/wallstreetbets for mentions of the fund.
Posts are deduplicated by URL and ranked by score.
"""

from __future__ import annotations
import json
import logging
import time
import urllib.parse
import urllib.request
from typing import Optional

logger = logging.getLogger(__name__)

_SUBREDDITS = [
    "investing",
    "SecurityAnalysis",
    "ValueInvesting",
    "hedgefund",
    "stocks",
    "wallstreetbets",
]
_SEARCH_URL = "https://www.reddit.com/r/{sub}/search.json"
_HEADERS = {"User-Agent": "fund-research-bot/1.0 (educational; contact@example.com)"}


def fetch_reddit(query: str, max_per_sub: int = 5) -> tuple[list[dict], Optional[str]]:
    """
    Search Reddit for `query` across configured subreddits.
    Returns (posts, note). note is None on success or a warning string if all subs fail.
    Posts: [{"title", "url", "subreddit", "score", "created_utc", "num_comments"}]
    """
    seen_urls: set[str] = set()
    posts: list[dict] = []
    errors: list[str] = []

    for sub in _SUBREDDITS:
        params = urllib.parse.urlencode({
            "q": query,
            "sort": "top",
            "t": "year",
            "limit": max_per_sub,
            "restrict_sr": "1",
        })
        url = f"{_SEARCH_URL.format(sub=sub)}?{params}"
        try:
            req = urllib.request.Request(url, headers=_HEADERS)
            with urllib.request.urlopen(req, timeout=10) as r:
                data = json.loads(r.read())
        except Exception as exc:
            errors.append(f"r/{sub}: {exc}")
            time.sleep(0.5)
            continue

        for child in data.get("data", {}).get("children", []):
            d = child.get("data", {})
            permalink = "https://reddit.com" + d.get("permalink", "")
            if permalink in seen_urls:
                continue
            seen_urls.add(permalink)
            posts.append({
                "title": d.get("title", ""),
                "url": permalink,
                "subreddit": sub,
                "score": d.get("score", 0),
                "created_utc": d.get("created_utc", 0),
                "num_comments": d.get("num_comments", 0),
            })
        time.sleep(0.3)  # rate-limit courtesy

    posts.sort(key=lambda p: -p["score"])

    if errors and not posts:
        return [], f"All Reddit subreddits failed: {'; '.join(errors[:3])}"
    return posts[:20], None
