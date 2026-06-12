"""
Stock Suggester — FastAPI backend

Run with: uvicorn main:app --host 0.0.0.0 --port 8001 --reload

Background jobs:
  • Stock scan       — every SCAN_INTERVAL_MINUTES (default 30)
  • Sector report    — daily at 10:00 AM ET (after market open)
  • AI self-improve  — every AI_IMPROVEMENT_INTERVAL_HOURS (default 4)
  • Auto-reports     — generates research for top 5 picks if not cached

Endpoints:
  POST /auth/login
  POST /auth/logout
  GET  /auth/status
  GET  /stocks/suggestions
  POST /stocks/scan
  GET  /stocks/history
  GET  /research/reports
  GET  /research/report/{ticker}
  POST /research/generate/{ticker}
  POST /research/generate-batch
  GET  /sectors/today
  GET  /sectors/history
  POST /sectors/generate
  GET  /ai/insights
  GET  /ai/weights
  POST /ai/run
  GET  /status
"""

import asyncio
import logging
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, date, timedelta, timezone
from zoneinfo import ZoneInfo

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional

import robinhood_client as rh
from analyzer import scan_universe
from ai_loop import run_ai_improvement
from research_writer import generate_report, list_cached_reports, load_cached_report
from sector_reporter import generate_sector_report, load_sector_report, list_sector_reports
from storage import load_weights, load_suggestions_history, append_suggestions, load_ai_insights
from config import (
    RH_USERNAME, RH_PASSWORD, DEFAULT_UNIVERSE,
    SCAN_INTERVAL_MINUTES, AI_IMPROVEMENT_INTERVAL_HOURS, ANTHROPIC_API_KEY,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s — %(message)s")
logger = logging.getLogger(__name__)

ET = ZoneInfo("America/New_York")

# ─── State ───────────────────────────────────────────────────────────────────

_state = {
    "last_suggestions": [],
    "last_scan_at": None,
    "is_scanning": False,
    "scan_count": 0,
    "sector_report_date": None,
    "ai_last_run_at": None,
    "ai_run_count": 0,
    "started_at": datetime.utcnow().isoformat(),
}

# ─── Core scan ───────────────────────────────────────────────────────────────

async def _do_scan():
    if _state["is_scanning"]:
        return
    _state["is_scanning"] = True
    try:
        weights = load_weights()
        rh_tickers = rh.get_portfolio_tickers() if rh.is_authenticated() else []
        combined = list(dict.fromkeys(rh_tickers + DEFAULT_UNIVERSE))
        logger.info(f"Scanning {len(combined)} tickers…")

        results = await asyncio.get_event_loop().run_in_executor(
            None, scan_universe, combined, weights, weights.get("min_composite_score", 0.0)
        )

        _state["last_suggestions"] = results
        _state["last_scan_at"] = datetime.utcnow().isoformat()
        _state["scan_count"] += 1

        if results:
            append_suggestions(results[:50], str(uuid.uuid4())[:8])
        logger.info(f"Scan #{_state['scan_count']} done — {len(results)} signals")
    except Exception as e:
        logger.error(f"Scan error: {e}")
    finally:
        _state["is_scanning"] = False


async def _scan_loop():
    while True:
        await _do_scan()
        await asyncio.sleep(SCAN_INTERVAL_MINUTES * 60)


# ─── Sector report scheduler ─────────────────────────────────────────────────

def _seconds_until_next_report():
    """Seconds until 10:00 AM ET tomorrow (or today if before 10 AM)."""
    now_et = datetime.now(ET)
    target = now_et.replace(hour=10, minute=0, second=0, microsecond=0)
    if now_et >= target:
        target += timedelta(days=1)
    return (target - now_et).total_seconds()


async def _sector_loop():
    # Generate immediately on startup if today's report is missing
    await asyncio.sleep(120)  # Wait for first scan to populate data
    if not load_sector_report(date.today().isoformat()):
        logger.info("Generating initial sector report…")
        await asyncio.get_event_loop().run_in_executor(
            None, generate_sector_report, _state["last_suggestions"], False
        )
        _state["sector_report_date"] = date.today().isoformat()

    while True:
        secs = _seconds_until_next_report()
        logger.info(f"Next sector report in {secs/3600:.1f}h")
        await asyncio.sleep(secs)
        logger.info("Running scheduled daily sector report…")
        try:
            await asyncio.get_event_loop().run_in_executor(
                None, generate_sector_report, _state["last_suggestions"], True
            )
            _state["sector_report_date"] = date.today().isoformat()
        except Exception as e:
            logger.error(f"Sector report error: {e}")


# ─── AI self-improvement loop ─────────────────────────────────────────────────

async def _ai_loop():
    await asyncio.sleep(3600)
    while True:
        try:
            logger.info("Running AI self-improvement cycle…")
            result = await asyncio.get_event_loop().run_in_executor(None, run_ai_improvement)
            if result:
                _state["ai_last_run_at"] = datetime.utcnow().isoformat()
                _state["ai_run_count"] += 1
        except Exception as e:
            logger.error(f"AI loop error: {e}")
        await asyncio.sleep(AI_IMPROVEMENT_INTERVAL_HOURS * 3600)


# ─── Auto-report for top picks ───────────────────────────────────────────────

async def _auto_report_loop():
    while True:
        await asyncio.sleep(300)
        for stock in _state["last_suggestions"][:5]:
            if not load_cached_report(stock["ticker"]):
                try:
                    logger.info(f"Auto-generating report for {stock['ticker']}")
                    await asyncio.get_event_loop().run_in_executor(
                        None, generate_report, stock["ticker"], False
                    )
                    await asyncio.sleep(10)
                except Exception as e:
                    logger.warning(f"Auto-report failed for {stock['ticker']}: {e}")


# ─── Lifespan ─────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    if RH_USERNAME and RH_PASSWORD:
        result = rh.login(RH_USERNAME, RH_PASSWORD)
        if result["success"]:
            logger.info("Auto-logged in to Robinhood")
        else:
            logger.warning(f"Auto-login failed: {result['error']}")

    tasks = [
        asyncio.create_task(_scan_loop()),
        asyncio.create_task(_sector_loop()),
        asyncio.create_task(_ai_loop()),
        asyncio.create_task(_auto_report_loop()),
    ]
    yield
    for t in tasks:
        t.cancel()


# ─── App ─────────────────────────────────────────────────────────────────────

app = FastAPI(title="Stock Suggester", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

# ─── Models ──────────────────────────────────────────────────────────────────

class LoginRequest(BaseModel):
    username: str
    password: str
    mfa_code: Optional[str] = None

class BatchReportRequest(BaseModel):
    tickers: Optional[list[str]] = None
    top_n: int = 5

# ─── Status ───────────────────────────────────────────────────────────────────

@app.get("/status")
def get_status():
    return {
        **_state,
        "robinhood_connected": rh.is_authenticated(),
        "account": rh.get_account_info() if rh.is_authenticated() else {},
        "weights": load_weights(),
        "cached_reports": len(list_cached_reports()),
        "sector_reports_available": len(list_sector_reports()),
    }

# ─── Auth ─────────────────────────────────────────────────────────────────────

@app.post("/auth/login")
def login(body: LoginRequest):
    result = rh.login(body.username, body.password, body.mfa_code)
    if not result["success"]:
        raise HTTPException(status_code=401, detail=result["error"])
    return {"ok": True}

@app.post("/auth/logout")
def logout():
    rh.logout()
    return {"ok": True}

@app.get("/auth/status")
def auth_status():
    return {"authenticated": rh.is_authenticated(), "account": rh.get_account_info() if rh.is_authenticated() else {}}

# ─── Stock signals ────────────────────────────────────────────────────────────

@app.get("/stocks/suggestions")
def get_suggestions(limit: int = 100):
    cached_tickers = {r["ticker"] for r in list_cached_reports()}
    suggestions = []
    for s in _state["last_suggestions"][:limit]:
        s = dict(s)
        s["has_report"] = s["ticker"] in cached_tickers
        suggestions.append(s)
    return {
        "suggestions": suggestions,
        "last_scan_at": _state["last_scan_at"],
        "scan_count": _state["scan_count"],
        "total": len(suggestions),
        "weights": load_weights(),
    }

@app.post("/stocks/scan")
async def trigger_scan():
    if _state["is_scanning"]:
        return {"ok": False, "message": "Scan already in progress"}
    asyncio.create_task(_do_scan())
    return {"ok": True, "message": "Scan started"}

@app.get("/stocks/history")
def get_history(limit: int = 20):
    history = load_suggestions_history()
    return {"batches": history[-limit:][::-1], "total_batches": len(history)}

# ─── Research reports ─────────────────────────────────────────────────────────

@app.get("/research/reports")
def list_reports():
    return {"reports": list_cached_reports()}

@app.get("/research/report/{ticker}")
def get_report(ticker: str):
    report = load_cached_report(ticker.upper())
    if not report:
        raise HTTPException(status_code=404, detail=f"No report for {ticker}")
    return report

@app.post("/research/generate/{ticker}")
async def generate_report_endpoint(ticker: str, force: bool = Query(False)):
    ticker = ticker.upper()
    report = await asyncio.get_event_loop().run_in_executor(None, generate_report, ticker, force)
    if report is None:
        raise HTTPException(status_code=503, detail="Report generation failed. Check ANTHROPIC_API_KEY.")
    return report

@app.post("/research/generate-batch")
async def generate_batch(body: BatchReportRequest):
    tickers = [t.upper() for t in body.tickers] if body.tickers else [s["ticker"] for s in _state["last_suggestions"][:body.top_n]]
    if not tickers:
        return {"ok": False, "message": "No tickers — run a scan first"}

    async def _run():
        for t in tickers:
            try:
                await asyncio.get_event_loop().run_in_executor(None, generate_report, t, False)
                await asyncio.sleep(5)
            except Exception as e:
                logger.warning(f"Batch report failed for {t}: {e}")

    asyncio.create_task(_run())
    return {"ok": True, "message": f"Generating reports for: {tickers}", "count": len(tickers)}

# ─── Sector reports ───────────────────────────────────────────────────────────

@app.get("/sectors/today")
def get_today_sector_report():
    report = load_sector_report(date.today().isoformat())
    if not report:
        raise HTTPException(status_code=404, detail="No sector report yet. POST /sectors/generate to create one.")
    return report

@app.get("/sectors/history")
def get_sector_history(limit: int = 7):
    dates = list_sector_reports()[:limit]
    reports = []
    for d in dates:
        r = load_sector_report(d)
        if r:
            reports.append({
                "date": r.get("date"),
                "overall_stance": r.get("overall_stance"),
                "conviction": r.get("conviction"),
                "top_sector": r.get("top_sector"),
                "weakest_sector": r.get("weakest_sector"),
                "market_summary": r.get("market_summary"),
                "generated_at": r.get("generated_at"),
            })
    return {"reports": reports}

@app.post("/sectors/generate")
async def trigger_sector_report(force: bool = Query(False)):
    if not ANTHROPIC_API_KEY:
        raise HTTPException(status_code=503, detail="ANTHROPIC_API_KEY not set")
    asyncio.create_task(
        asyncio.get_event_loop().run_in_executor(
            None, generate_sector_report, _state["last_suggestions"], force
        )
    )
    return {"ok": True, "message": "Sector report generation started"}

# ─── AI ───────────────────────────────────────────────────────────────────────

@app.get("/ai/insights")
def get_insights(limit: int = 20):
    insights = load_ai_insights()
    return {"insights": insights[-limit:][::-1], "total": len(insights), "last_run_at": _state["ai_last_run_at"], "run_count": _state["ai_run_count"]}

@app.get("/ai/weights")
def get_weights():
    return load_weights()

@app.post("/ai/run")
async def trigger_ai():
    asyncio.create_task(asyncio.get_event_loop().run_in_executor(None, run_ai_improvement))
    return {"ok": True, "message": "AI improvement cycle started"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8001, reload=True)
