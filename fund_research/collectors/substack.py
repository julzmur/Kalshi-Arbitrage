"""
Substack collector — searches Substack's unofficial search endpoint.
Returns post titles, publication names, and URLs. No auth required.
"""

from __future__ import annotations
import json
import logging
import urllib.parse
import urllib.request
from typing import Optional

logger = logging.getLogger(__name__)

_SEARCH_URL = "https://substack.com/api/v1/post/search"
_HEADERS = {
    "User-Agent": "fund-research-bot/1.0",
    "Accept": "application/json",
}


def fetch_substack(query: str, max_results: int = 10) -> tuple[list[dict], Optional[str]]:
    """
    Search Substack for posts mentioning `query`.
    Returns (posts, note). note is None on success or an error string.
    Posts: [{"title", "url", "publication", "published_at"}]
    """
    params = urllib.parse.urlencode({"query": query, "more_results": max_results})
    url = f"{_SEARCH_URL}?{params}"

    try:
        req = urllib.request.Request(url, headers=_HEADERS)
        with urllib.request.urlopen(req, timeout=10) as r:
            data = json.loads(r.read())
    except Exception as exc:
        return [], f"Substack search failed: {exc}"

    results = data if isinstance(data, list) else data.get("posts", [])
    posts = []
    for item in results[:max_results]:
        canonical = item.get("canonical_url") or item.get("url", "")
        pub = item.get("publication", {}) or {}
        posts.append({
            "title": item.get("title", ""),
            "url": canonical,
            "publication": pub.get("name", item.get("subdomain", "")),
            "published_at": item.get("post_date", ""),
        })
    return [p for p in posts if p["title"]], None
