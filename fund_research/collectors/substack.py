"""
Substack collector — searches Substack's internal search API.
No auth required. Uses the same endpoint the Substack web app calls.
"""

from __future__ import annotations
import json
import logging
import urllib.parse
import urllib.request
from typing import Optional

logger = logging.getLogger(__name__)

# Substack's actual search endpoint used by their web frontend
_SEARCH_URL = "https://substack.com/api/v1/search/posts"
_HEADERS = {
    "User-Agent": "python:fund-research:v1.0 (educational tool)",
    "Accept": "application/json",
    "Referer": "https://substack.com/",
}


def fetch_substack(query: str, max_results: int = 10) -> tuple[list[dict], Optional[str]]:
    """
    Search Substack for posts mentioning `query`.
    Returns (posts, note). note is None on success or an info string on failure.
    Posts: [{"title", "url", "publication", "published_at"}]
    """
    params = urllib.parse.urlencode({"query": query, "offset": 0, "limit": max_results})
    url = f"{_SEARCH_URL}?{params}"

    try:
        req = urllib.request.Request(url, headers=_HEADERS)
        with urllib.request.urlopen(req, timeout=10) as r:
            raw = r.read()
            data = json.loads(raw)
    except Exception as exc:
        return [], f"Substack search failed: {exc}"

    # Response may be a list of posts or {"posts": [...]}
    if isinstance(data, list):
        items = data
    elif isinstance(data, dict):
        items = data.get("posts", data.get("results", []))
    else:
        return [], "Substack returned unexpected response format"

    posts = []
    for item in items[:max_results]:
        canonical = item.get("canonical_url") or item.get("url", "")
        pub = item.get("publication") or {}
        if isinstance(pub, str):
            pub_name = pub
        else:
            pub_name = pub.get("name", "") or item.get("subdomain", "")
        title = item.get("title", "")
        if not title:
            continue
        posts.append({
            "title": title,
            "url": canonical,
            "publication": pub_name,
            "published_at": item.get("post_date", "") or item.get("publishedAt", ""),
        })

    if not posts and not items:
        return [], "Substack returned no results for this query"
    return posts, None
