#!/usr/bin/env python3
"""
Research pipeline — build fund dossiers from all available sources.

Usage:
  python research.py                    # Generate dossiers for all tracked funds
  python research.py --fund 1067983     # Single fund by CIK
  python research.py --no-overlap       # Skip cross-fund overlap analysis

Output:
  data/dossiers/<CIK>.json   — full structured dossier
  data/dossiers/<CIK>.md     — human-readable markdown report
  data/dossiers/index.json   — dashboard summary index

Cron example (nightly at 2am):
  0 2 * * * cd /path/to/Kalshi-Arbitrage && python research.py >> logs/research.log 2>&1
"""

import argparse
import json
import logging
import os
import sys

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
logger = logging.getLogger(__name__)

FUNDS_FILE = "data/funds.json"


def _load_funds() -> dict:
    if not os.path.exists(FUNDS_FILE):
        return {}
    with open(FUNDS_FILE) as f:
        return json.load(f)


def _load_cached_portfolio(cik: str):
    """Load the cached portfolio object from tracker.py's last --run output."""
    from fund_research.portfolio_analytics import Portfolio, Holding
    path = f"data/portfolios/{cik}.json"
    if not os.path.exists(path):
        return None
    # The cached file has the analyze() output, not a raw Portfolio object.
    # Re-build a Portfolio from it for overlap analysis.
    with open(path) as f:
        d = json.load(f)
    p = Portfolio(fund_cik=cik, fund_name=d.get("fund_name", ""), period=d.get("period", ""))
    for h in d.get("top_10", []):
        from fund_research.portfolio_analytics import Holding
        p.holdings.append(Holding(
            cusip=h.get("cusip", ""),
            name=h.get("name", ""),
            value=h.get("value_thousands", 0),
            shares=h.get("shares", 0),
        ))
    return p


def run_fund(cik: str, fund_name: str, peer_portfolios, output_dir: str) -> None:
    from fund_research.dossier import build_dossier, save_dossier

    print(f"\n{'='*60}")
    print(f"  {fund_name}  (CIK {cik})")
    print(f"{'='*60}")

    dossier = build_dossier(cik, fund_name, peer_portfolios)

    # Print summary
    p = dossier.get("portfolio", {})
    if p:
        print(f"  Portfolio: {p.get('period')} | {p.get('position_count')} positions | "
              f"HHI {p.get('hhi', 0):.0f} [{p.get('concentration')}] | "
              f"Top-10 weight {p.get('top_10_weight_pct', 0):.1f}%")
    else:
        print("  Portfolio: no data")

    print(f"  News: {len(dossier.get('news', []))} articles")
    print(f"  Reddit: {len(dossier.get('reddit', []))} posts")
    print(f"  Substack: {len(dossier.get('substack', []))} posts")
    print(f"  Overlap: {len(dossier.get('cross_fund_overlap', []))} shared positions")

    notes = dossier.get("collector_notes", [])
    if notes:
        print(f"  Collector notes ({len(notes)}):")
        for n in notes:
            print(f"    ⚠  {n}")

    json_path, md_path = save_dossier(dossier, output_dir)
    print(f"  Saved: {json_path}")
    print(f"  Saved: {md_path}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate fund research dossiers.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("--fund", metavar="CIK", help="Only generate dossier for this fund")
    parser.add_argument("--output-dir", default="data/dossiers", metavar="DIR",
                        help="Output directory (default: data/dossiers)")
    parser.add_argument("--no-overlap", action="store_true",
                        help="Skip cross-fund overlap analysis")
    args = parser.parse_args()

    funds = _load_funds()
    if not funds:
        print("No funds tracked. Add one first: python tracker.py --add <CIK>")
        sys.exit(1)

    if args.fund:
        cik = str(int(args.fund.lstrip("0") or "0"))
        if cik not in funds:
            print(f"CIK {cik} not in tracked funds. Use: python tracker.py --add {cik}")
            sys.exit(1)
        target_funds = {cik: funds[cik]}
    else:
        target_funds = funds

    # Build peer portfolio list for overlap analysis (skip if --no-overlap)
    peer_portfolios = []
    if not args.no_overlap:
        for cik in funds:
            p = _load_cached_portfolio(cik)
            if p:
                peer_portfolios.append(p)

    os.makedirs(args.output_dir, exist_ok=True)

    for cik, f in target_funds.items():
        run_fund(cik, f["name"], peer_portfolios, args.output_dir)

    # Rebuild the index for the dashboard
    from fund_research.dossier import rebuild_index
    index_path = rebuild_index(args.output_dir)
    print(f"\nIndex rebuilt: {index_path}")
    print(f"\nDone. Open the research dashboard:")
    print(f"  python -m http.server 8000")
    print(f"  http://localhost:8000/research.html")


if __name__ == "__main__":
    main()
