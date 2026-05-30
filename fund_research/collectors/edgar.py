"""
SEC EDGAR data collector.
Uses only urllib (stdlib) — no third-party dependencies.
Fetches 13F-HR filings via the submissions API and parses holdings XML.
"""

from __future__ import annotations
import json
import logging
import re
import time
import urllib.request
import xml.etree.ElementTree as ET
from typing import Optional

import os

from fund_research.portfolio_analytics import Holding, Portfolio

logger = logging.getLogger(__name__)

_SUBMISSIONS = "https://data.sec.gov/submissions/CIK{cik:010d}.json"
_ARCHIVES = "https://www.sec.gov/Archives/edgar/data/{cik}/{acc_flat}/"

# EDGAR requires a contact string: "CompanyName contact@email.com"
# Set EDGAR_CONTACT env var, e.g.: export EDGAR_CONTACT="Acme Research admin@acme.com"
_EDGAR_CONTACT = os.environ.get("EDGAR_CONTACT", "").strip()
if not _EDGAR_CONTACT:
    _EDGAR_CONTACT = "FundResearchBot admin@example.com"
    logger.debug(
        "EDGAR_CONTACT not set — using placeholder. "
        "Set it to a real company + email to avoid 403s from EDGAR."
    )
_HEADERS = {"User-Agent": _EDGAR_CONTACT}


# ---------------------------------------------------------------------------
# HTTP helper
# ---------------------------------------------------------------------------

def _fetch(url: str, retries: int = 2) -> Optional[bytes]:
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers=_HEADERS)
            with urllib.request.urlopen(req, timeout=15) as r:
                return r.read()
        except Exception as exc:
            if attempt < retries:
                time.sleep(2 ** attempt)
            else:
                logger.warning("EDGAR fetch failed %s: %s", url, exc)
                return None
    return None


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def get_fund_profile(cik: str) -> dict:
    """Fetch fund name and metadata from EDGAR submissions endpoint."""
    url = _SUBMISSIONS.format(cik=int(cik))
    data = _fetch(url)
    if not data:
        return {}
    try:
        d = json.loads(data)
        return {
            "name": d.get("name", ""),
            "sic": d.get("sic", ""),
            "sic_description": d.get("sicDescription", ""),
            "state": d.get("stateOfIncorporation", ""),
        }
    except Exception as exc:
        logger.warning("Profile parse error CIK %s: %s", cik, exc)
        return {}


def get_filing_history(cik: str, form: str = "13F-HR", limit: int = 8) -> list[dict]:
    """Return recent filings of the given form type for a CIK."""
    url = _SUBMISSIONS.format(cik=int(cik))
    data = _fetch(url)
    if not data:
        return []
    try:
        d = json.loads(data)
        recent = d.get("filings", {}).get("recent", {})
        forms = recent.get("form", [])
        accessions = recent.get("accessionNumber", [])
        dates = recent.get("filingDate", [])
        results = []
        for i, f in enumerate(forms):
            if f == form:
                results.append({
                    "accession": accessions[i],
                    "filed": dates[i],
                    "form": f,
                })
                if len(results) >= limit:
                    break
        return results
    except Exception as exc:
        logger.warning("Filing history error CIK %s: %s", cik, exc)
        return []


def get_activist_stakes(cik: str) -> int:
    """Count SC 13D filings (activist / >5% stakes) by this filer."""
    url = (
        "https://efts.sec.gov/LATEST/search-index"
        f"?q=%22{cik}%22&forms=SC+13D&dateRange=custom&startdt=2010-01-01&enddt=2030-12-31"
    )
    data = _fetch(url)
    if not data:
        return 0
    try:
        d = json.loads(data)
        return int(d.get("hits", {}).get("total", {}).get("value", 0))
    except Exception:
        return 0


def fetch_latest_portfolio(cik: str, fund_name: str) -> Optional[Portfolio]:
    """
    Download and parse the most recent 13F information table for a CIK.
    Returns None if the filing cannot be fetched or parsed.
    """
    filings = get_filing_history(cik, "13F-HR", limit=1)
    if not filings:
        logger.info("No 13F-HR filings found for CIK %s", cik)
        return None

    filing = filings[0]
    acc = filing["accession"]               # e.g. "0001067983-24-000009"
    period = _acc_to_period(filing["filed"])
    acc_flat = acc.replace("-", "")         # "0001067983240000009"

    # Fetch the HTML index to discover the information table XML filename
    index_url = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{acc_flat}/{acc}-index.htm"
    index_html = _fetch(index_url)
    if not index_html:
        logger.warning("Cannot fetch filing index for CIK %s acc %s", cik, acc)
        return None

    xml_path = _find_infotable_path(index_html.decode("utf-8", errors="ignore"))
    if not xml_path:
        logger.warning("No infotable XML found in index for CIK %s", cik)
        return None

    # xml_path may be relative or absolute
    if xml_path.startswith("/"):
        xml_url = "https://www.sec.gov" + xml_path
    else:
        xml_url = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{acc_flat}/{xml_path}"

    xml_data = _fetch(xml_url)
    if not xml_data:
        logger.warning("Cannot fetch infotable XML for CIK %s", cik)
        return None

    return _parse_infotable(xml_data, cik, fund_name, period)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _acc_to_period(filed_date: str) -> str:
    """Convert filing date 'YYYY-MM-DD' to 'YYYY-Qn' label."""
    try:
        year, month = int(filed_date[:4]), int(filed_date[5:7])
        q = (month - 1) // 3 + 1
        return f"{year}-Q{q}"
    except Exception:
        return filed_date[:7]


def _find_infotable_path(html: str) -> Optional[str]:
    """Extract the href to the information table XML from the filing index HTML."""
    # Look for an <a href="..."> whose text or document-type mentions infotable
    patterns = [
        r'href="([^"]+\.xml)"[^>]*>[^<]*(?:INFORMATION TABLE|infotable|13fInfoTable)',
        r'(?:INFORMATION TABLE|infotable)[^<]*<[^>]+href="([^"]+\.xml)"',
        r'href="([^"]*infotable[^"]*\.xml)"',
        r'href="([^"]*13fInfoTable[^"]*\.xml)"',
        r'href="([^"]*form13f[^"]*\.xml)"',
    ]
    for pat in patterns:
        m = re.search(pat, html, re.IGNORECASE)
        if m:
            return m.group(1)

    # Fallback: any .xml link in the filing (take first non-primary)
    all_xml = re.findall(r'href="([^"]+\.xml)"', html, re.IGNORECASE)
    for x in all_xml:
        low = x.lower()
        if "index" not in low and "header" not in low:
            return x
    return None


def _strip_ns(xml_text: str) -> str:
    """Remove XML namespace declarations and prefixes for uniform parsing."""
    xml_text = re.sub(r'\s+xmlns(?::\w+)?="[^"]*"', "", xml_text)
    xml_text = re.sub(r"<(\w+):", "<", xml_text)
    xml_text = re.sub(r"</(\w+):", "</", xml_text)
    return xml_text


def _parse_infotable(xml_bytes: bytes, cik: str, fund_name: str, period: str) -> Portfolio:
    """Parse a 13F information table XML blob into a Portfolio."""
    portfolio = Portfolio(fund_cik=cik, fund_name=fund_name, period=period)

    xml_text = _strip_ns(xml_bytes.decode("utf-8", errors="ignore"))
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        logger.warning("XML parse error for CIK %s: %s", cik, exc)
        return portfolio

    for entry in root.iter("infoTable"):
        name_el = entry.find("nameOfIssuer")
        cusip_el = entry.find("cusip")
        value_el = entry.find("value")
        shares_el = entry.find("sshPrnamt")
        option_el = entry.find("putCall")

        if name_el is None or value_el is None:
            continue
        try:
            portfolio.holdings.append(Holding(
                cusip=cusip_el.text.strip() if cusip_el is not None else "",
                name=name_el.text.strip(),
                value=int(value_el.text.replace(",", "").strip()),
                shares=int(shares_el.text.replace(",", "").strip()) if shares_el is not None else 0,
                option_type=option_el.text.strip() if option_el is not None else None,
            ))
        except (ValueError, AttributeError):
            continue

    return portfolio
