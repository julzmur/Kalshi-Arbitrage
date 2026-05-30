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
import os

# Reddit's official policy: <platform>:<app ID>:<version> (by /u/<username>)
# Set REDDIT_USER to your Reddit username to stay compliant.
_REDDIT_USER = os.environ.get("REDDIT_USER", "").strip()
_UA_SUFFIX = f" (by /u/{_REDDIT_USER})" if _REDDIT_USER else " (educational tool)"
_HEADERS = {
    "User-Agent": f"python:fund-research:v1.0{_UA_SUFFIX}",
    "Accept": "application/json",
}

_SEARCH_URL = "https://www.reddit.com/r/{sub}/search.json"
_GLOBAL_SEARCH_URL = "https://www.reddit.com/search.json"


def fetch_reddit(query: str, max_per_sub: int = 5) -> tuple[list[dict], Optional[str]]:
    """
    Search Reddit for `query` across configured subreddits, then fall back to
    a single cross-reddit search if per-subreddit searches all fail.
    Returns (posts, note). note is None on success or an info string on full failure.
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
            "restrict_sr": "on",
        })
        url = f"{_SEARCH_URL.format(sub=sub)}?{params}"
        try:
            req = urllib.request.Request(url, headers=_HEADERS)
            with urllib.request.urlopen(req, timeout=10) as r:
                data = json.loads(r.read())
            _collect(data, sub, seen_urls, posts)
        except urllib.error.HTTPError as exc:
            errors.append(f"r/{sub}: HTTP {exc.code}")
            if exc.code == 429:
                time.sleep(2)
        except Exception as exc:
            errors.append(f"r/{sub}: {exc}")
        time.sleep(0.5)

    # Fallback: global Reddit search if all subreddits failed
    if not posts and errors:
        try:
            params = urllib.parse.urlencode({
                "q": query, "sort": "top", "t": "year",
                "limit": max_per_sub * 3, "type": "link",
            })
            url = f"{_GLOBAL_SEARCH_URL}?{params}"
            req = urllib.request.Request(url, headers=_HEADERS)
            with urllib.request.urlopen(req, timeout=10) as r:
                data = json.loads(r.read())
            _collect(data, None, seen_urls, posts)
        except Exception as exc:
            errors.append(f"global search: {exc}")

    posts.sort(key=lambda p: -p["score"])

    if errors and not posts:
        return [], f"Reddit unavailable: {'; '.join(errors[:2])}"
    return posts[:20], None


def _collect(data: dict, sub: Optional[str], seen: set, out: list) -> None:
    for child in data.get("data", {}).get("children", []):
        d = child.get("data", {})
        permalink = "https://reddit.com" + d.get("permalink", "")
        if permalink in seen:
            continue
        seen.add(permalink)
        out.append({
            "title": d.get("title", ""),
            "url": permalink,
            "subreddit": sub or d.get("subreddit", ""),
            "score": d.get("score", 0),
            "created_utc": d.get("created_utc", 0),
            "num_comments": d.get("num_comments", 0),
        })
