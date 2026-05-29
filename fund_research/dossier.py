"""
Dossier assembler — runs all collectors for a fund and produces a
structured JSON dossier + a markdown report.
Each collector failure is logged under "collector_notes" instead of crashing.
"""

from __future__ import annotations
import datetime
import json
import logging
import os
from typing import Optional

from fund_research.portfolio_analytics import analyze, cross_fund_overlap, Portfolio
from fund_research.collectors.edgar import (
    get_fund_profile,
    get_filing_history,
    get_activist_stakes,
    fetch_latest_portfolio,
)
from fund_research.collectors.news import fetch_news
from fund_research.collectors.reddit import fetch_reddit
from fund_research.collectors.substack import fetch_substack

logger = logging.getLogger(__name__)


def build_dossier(cik: str, fund_name: str, peer_portfolios: Optional[list[Portfolio]] = None) -> dict:
    """
    Assemble a full research dossier for one fund.
    Never raises — failures are captured in collector_notes.
    """
    notes: list[str] = []

    # --- EDGAR profile -------------------------------------------------------
    try:
        profile = get_fund_profile(cik)
        fund_name = profile.get("name") or fund_name
        filings = get_filing_history(cik, limit=6)
        activist_count = get_activist_stakes(cik)
    except Exception as exc:
        profile, filings, activist_count = {}, [], 0
        notes.append(f"EDGAR profile collector failed: {exc}")

    # --- Portfolio analytics -------------------------------------------------
    portfolio_data: dict = {}
    portfolio_obj: Optional[Portfolio] = None
    try:
        portfolio_obj = fetch_latest_portfolio(cik, fund_name)
        if portfolio_obj:
            portfolio_data = analyze(portfolio_obj)
        else:
            notes.append("No 13F portfolio data available (fund may not be a 13F filer)")
    except Exception as exc:
        notes.append(f"Portfolio analytics failed: {exc}")

    # --- Cross-fund overlap --------------------------------------------------
    overlap: list[dict] = []
    if peer_portfolios and portfolio_obj:
        try:
            overlap = cross_fund_overlap([portfolio_obj] + peer_portfolios)
        except Exception as exc:
            notes.append(f"Cross-fund overlap failed: {exc}")

    # --- News ----------------------------------------------------------------
    news: list[dict] = []
    try:
        news, note = fetch_news(fund_name)
        if note:
            notes.append(note)
    except Exception as exc:
        notes.append(f"News collector failed: {exc}")

    # --- Reddit --------------------------------------------------------------
    reddit: list[dict] = []
    try:
        reddit, note = fetch_reddit(fund_name)
        if note:
            notes.append(note)
    except Exception as exc:
        notes.append(f"Reddit collector failed: {exc}")

    # --- Substack ------------------------------------------------------------
    substack: list[dict] = []
    try:
        substack, note = fetch_substack(fund_name)
        if note:
            notes.append(note)
    except Exception as exc:
        notes.append(f"Substack collector failed: {exc}")

    return {
        "cik": cik,
        "fund_name": fund_name,
        "generated_at": datetime.datetime.utcnow().isoformat() + "Z",
        "edgar": {
            "profile": profile,
            "recent_filings": filings,
            "activist_stakes": activist_count,
        },
        "portfolio": portfolio_data,
        "cross_fund_overlap": overlap,
        "news": news,
        "reddit": reddit,
        "substack": substack,
        "collector_notes": notes,
    }


def render_markdown(dossier: dict) -> str:
    """Render a dossier dict as a human-readable markdown string."""
    lines: list[str] = []
    fn = dossier["fund_name"]
    cik = dossier["cik"]
    ts = dossier["generated_at"]

    lines += [
        f"# Fund Dossier: {fn}",
        f"**CIK:** {cik}  |  **Generated:** {ts}",
        "",
    ]

    # --- EDGAR profile -------------------------------------------------------
    profile = dossier.get("edgar", {}).get("profile", {})
    if profile:
        lines += [
            "## SEC Profile",
            f"- **Name:** {profile.get('name', fn)}",
            f"- **SIC:** {profile.get('sic', 'N/A')} — {profile.get('sic_description', '')}",
            f"- **State:** {profile.get('state', 'N/A')}",
            "",
        ]

    filings = dossier.get("edgar", {}).get("recent_filings", [])
    if filings:
        lines.append("### Recent 13F Filings")
        for f in filings[:5]:
            lines.append(f"- {f['filed']}  ({f['accession']})")
        lines.append("")

    activist = dossier.get("edgar", {}).get("activist_stakes", 0)
    if activist:
        lines += [f"**Activist (SC 13D) filings on record:** {activist}", ""]

    # --- Portfolio analytics -------------------------------------------------
    p = dossier.get("portfolio", {})
    if p:
        hhi = p.get("hhi", 0)
        lines += [
            "## Portfolio Analytics",
            f"- **Period:** {p.get('period', 'N/A')}",
            f"- **Total Reported Value:** ${p.get('total_value_thousands', 0):,}K",
            f"- **Positions:** {p.get('position_count', 0)}",
            f"- **HHI:** {hhi:.1f} — {p.get('concentration', 'N/A')} concentration",
            f"- **Top-10 Weight:** {p.get('top_10_weight_pct', 0):.1f}%",
            "",
            "### Top 10 Holdings",
            "| # | Name | Weight | Q-o-Q | New? |",
            "|---|------|--------|-------|------|",
        ]
        for i, h in enumerate(p.get("top_10", []), 1):
            qoq = f"{h['qoq_change_pct']:+.1f}%" if h["qoq_change_pct"] is not None else "—"
            new = "NEW" if h["is_new"] else ""
            lines.append(f"| {i} | {h['name']} | {h['weight_pct']:.2f}% | {qoq} | {new} |")
        lines.append("")

        act = p.get("activity", {})
        if act.get("new_buys"):
            lines += ["### New Buys This Quarter", ", ".join(act["new_buys"]), ""]
        if act.get("biggest_increases"):
            lines.append("### Biggest Increases")
            for x in act["biggest_increases"]:
                lines.append(f"- {x['name']}: +{x['pct']}%")
            lines.append("")
        if act.get("biggest_reductions"):
            lines.append("### Biggest Reductions")
            for x in act["biggest_reductions"]:
                lines.append(f"- {x['name']}: {x['pct']}%")
            lines.append("")

    # --- Cross-fund overlap --------------------------------------------------
    overlap = dossier.get("cross_fund_overlap", [])
    if overlap:
        lines += ["## Cross-Fund Overlap", "| Position | Held By |", "|----------|---------|"]
        for o in overlap[:10]:
            lines.append(f"| {o['name']} | {', '.join(o['funds'])} |")
        lines.append("")

    # --- News ----------------------------------------------------------------
    news = dossier.get("news", [])
    if news:
        lines += ["## Recent News"]
        for a in news[:5]:
            lines.append(f"- [{a['title']}]({a['url']}) — {a.get('source', '')} ({a.get('published_at', '')[:10]})")
        lines.append("")

    # --- Reddit --------------------------------------------------------------
    reddit = dossier.get("reddit", [])
    if reddit:
        lines += ["## Reddit Mentions"]
        for r in reddit[:5]:
            lines.append(f"- [{r['title']}]({r['url']}) (r/{r['subreddit']}, score {r['score']})")
        lines.append("")

    # --- Substack ------------------------------------------------------------
    substack = dossier.get("substack", [])
    if substack:
        lines += ["## Substack Coverage"]
        for s in substack[:5]:
            lines.append(f"- [{s['title']}]({s['url']}) — {s.get('publication', '')} ({s.get('published_at', '')[:10]})")
        lines.append("")

    # --- Collector notes -----------------------------------------------------
    notes = dossier.get("collector_notes", [])
    if notes:
        lines += ["## Collector Notes"]
        for n in notes:
            lines.append(f"- ⚠️ {n}")
        lines.append("")

    return "\n".join(lines)


def save_dossier(dossier: dict, output_dir: str = "data/dossiers") -> tuple[str, str]:
    """Write dossier as JSON and markdown. Returns (json_path, md_path)."""
    os.makedirs(output_dir, exist_ok=True)
    cik = dossier["cik"]
    json_path = os.path.join(output_dir, f"{cik}.json")
    md_path = os.path.join(output_dir, f"{cik}.md")

    with open(json_path, "w") as f:
        json.dump(dossier, f, indent=2)
    with open(md_path, "w") as f:
        f.write(render_markdown(dossier))

    return json_path, md_path


def rebuild_index(output_dir: str = "data/dossiers") -> str:
    """
    Scan the dossier directory and rebuild index.json with one summary
    entry per fund. Used by the research dashboard.
    """
    import glob
    entries = []
    for path in sorted(glob.glob(os.path.join(output_dir, "*.json"))):
        if os.path.basename(path) == "index.json":
            continue
        try:
            with open(path) as f:
                d = json.load(f)
            p = d.get("portfolio", {})
            entries.append({
                "cik": d["cik"],
                "fund_name": d["fund_name"],
                "generated_at": d.get("generated_at", ""),
                "hhi": p.get("hhi"),
                "concentration": p.get("concentration"),
                "position_count": p.get("position_count"),
                "total_value_thousands": p.get("total_value_thousands"),
                "period": p.get("period"),
                "collector_notes_count": len(d.get("collector_notes", [])),
            })
        except Exception as exc:
            logger.warning("Skipping %s: %s", path, exc)

    index_path = os.path.join(output_dir, "index.json")
    with open(index_path, "w") as f:
        json.dump(entries, f, indent=2)
    return index_path
