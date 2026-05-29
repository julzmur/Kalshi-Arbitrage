#!/usr/bin/env python3
"""
Fund Tracker CLI — manage the list of SEC filers to research.

Usage:
  python tracker.py --add 0001067983   # Track Berkshire Hathaway by CIK
  python tracker.py --list             # Show tracked funds
  python tracker.py --remove 1067983  # Stop tracking a fund
  python tracker.py --run              # Fetch + cache latest portfolios for all funds
"""

import argparse
import json
import logging
import os
import sys

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

FUNDS_FILE = "data/funds.json"


def _load_funds() -> dict:
    if not os.path.exists(FUNDS_FILE):
        return {}
    with open(FUNDS_FILE) as f:
        return json.load(f)


def _save_funds(funds: dict) -> None:
    os.makedirs("data", exist_ok=True)
    with open(FUNDS_FILE, "w") as f:
        json.dump(funds, f, indent=2)


def _normalize_cik(raw: str) -> str:
    return str(int(raw.lstrip("0") or "0"))


def cmd_add(cik_raw: str) -> None:
    from fund_research.collectors.edgar import get_fund_profile

    cik = _normalize_cik(cik_raw)
    funds = _load_funds()
    if cik in funds:
        print(f"Already tracking CIK {cik} ({funds[cik]['name']})")
        return

    print(f"Fetching SEC profile for CIK {cik} …")
    profile = get_fund_profile(cik)
    name = profile.get("name") or f"Unknown (CIK {cik})"
    funds[cik] = {"cik": cik, "name": name, "profile": profile}
    _save_funds(funds)
    print(f"Added: {name}")


def cmd_list() -> None:
    funds = _load_funds()
    if not funds:
        print("No funds tracked. Add one: python tracker.py --add <CIK>")
        return
    print(f"{'CIK':>12}  {'Fund Name'}")
    print("-" * 50)
    for cik, f in funds.items():
        print(f"{cik:>12}  {f['name']}")


def cmd_remove(cik_raw: str) -> None:
    cik = _normalize_cik(cik_raw)
    funds = _load_funds()
    if cik not in funds:
        print(f"CIK {cik} not tracked.")
        return
    name = funds.pop(cik)["name"]
    _save_funds(funds)
    print(f"Removed: {name}")


def cmd_run() -> None:
    from fund_research.collectors.edgar import fetch_latest_portfolio
    from fund_research.portfolio_analytics import analyze

    funds = _load_funds()
    if not funds:
        print("No funds tracked. Add one first: python tracker.py --add <CIK>")
        return

    os.makedirs("data/portfolios", exist_ok=True)
    for cik, f in funds.items():
        print(f"\nUpdating portfolio: {f['name']} …")
        portfolio = fetch_latest_portfolio(cik, f["name"])
        if portfolio is None:
            print("  No portfolio data available (fund may not file 13F).")
            continue
        result = analyze(portfolio)
        out_path = f"data/portfolios/{cik}.json"
        with open(out_path, "w") as fout:
            json.dump(result, fout, indent=2)
        print(
            f"  Saved {out_path}  "
            f"({result['position_count']} positions, "
            f"HHI {result['hhi']:.0f} [{result['concentration']}], "
            f"period {result['period']})"
        )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Track SEC filers for fund research.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("--add", metavar="CIK", help="Start tracking a fund by SEC CIK")
    parser.add_argument("--remove", metavar="CIK", help="Stop tracking a fund")
    parser.add_argument("--list", action="store_true", help="List tracked funds")
    parser.add_argument("--run", action="store_true", help="Fetch latest portfolios for all funds")

    args = parser.parse_args()

    if args.add:
        cmd_add(args.add)
    elif args.remove:
        cmd_remove(args.remove)
    elif args.list:
        cmd_list()
    elif args.run:
        cmd_run()
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
