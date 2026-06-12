"""
Stock Suggester — FastAPI backend

Run with: uvicorn main:app --host 0.0.0.0 --port 8001 --reload

Endpoints:
  POST /auth/login                    — Robinhood login
  POST /auth/logout                   — Logout
  GET  /auth/status                   — Auth state
  GET  /stocks/suggestions            — Latest scored buy signals
  POST /stocks/scan                   — Trigger a manual scan
  GET  /stocks/history                — Past scan batches
  GET  /research/reports              — List all cached research reports
  GET  /research/report/{ticker}      — Full report for a ticker
  POST /research/generate/{ticker}    — Generate/refresh a report
  POST /research/generate-batch       — Generate reports for top N suggestions
  GET  /ai/insights                   — AI self-improvement log
  GET  /ai/weights                    — Current scoring weights
  POST /ai/run                        — Trigger AI improvement cycle
  GET  /status                        — Overall backend status
"""

import asyncio
import logging
import uuid
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional

import robinhood_client as rh
from analyzer import scan_universe
from ai_loop import run_ai_improvement
from research_writer import generate_report, list_cached_reports, load_cached_report
from storage import load_weights, load_suggestions_history, append_suggestions, load_ai_insights
from config import (
    RH_USERNAME, RH_PASSWORD, DEFAULT_UNIVERSE,
    SCAN_INTERVAL_MINUTES, AI_IMPROVEMENT_INTERVAL_HOURS,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s — %(message)s")
logger = logging.getLogger(__name__)

# ─── State ───────────────────────────────────────────────────────────────────

_state = {
    "last_suggestions": [],
    "last_scan_at": None,
    "is_scanning": False,
    "scan_count": 0,
    "ai_last_run_at": None,
    "ai_run_count": 0,
    "report_queue": [],
    "started_at": datetime.utcnow().isoformat(),
}

# ─── Core scan logic ─────────────────────────────────────────────────────────

async def _do_scan():
    if _state["is_scanning"]:
        return
    _state["is_scanning"] = True
    try:
        weights = load_weights()
        universe = rh.get_portfolio_tickers() if rh.is_authenticated() else []
        combined = list(dict.fromkeys(universe + DEFAULT_UNIVERSE))
        logger.info(f"Scanning {len(combined)} tickers…")

        results = await asyncio.get_event_loop().run_in_executor(
            None, scan_universe, combined, weights, weights.get("min_composite_score", 0.0)
        )

        scan_id = str(uuid.uuid4())[:8]
        _state["last_suggestions"] = results
        _state["last_scan_at"] = datetime.utcnow().isoformat()
        _state["scan_count"] += 1

        if results:
            append_suggestions(results[:50], scan_id)
        logger.info(f"Scan #{_state['scan_count']} complete — {len(results)} signals")
    except Exception as e:
        logger.error(f"Scan error: {e}")
    finally:
        _state["is_scanning"] = False


async def _scan_loop():
    while True:
        await _do_scan()
        await asyncio.sleep(SCAN_INTERVAL_MINUTES * 60)


async def _ai_loop():
    await asyncio.sleep(3600)  # Wait 1h before first run
    while True:
        try:
            logger.info("Running AI improvement cycle…")
            result = await asyncio.get_event_loop().run_in_executor(None, run_ai_improvement)
            if result:
                _state["ai_last_run_at"] = datetime.utcnow().isoformat()
                _state["ai_run_count"] += 1
        except Exception as e:
            logger.error(f"AI loop error: {e}")
        await asyncio.sleep(AI_IMPROVEMENT_INTERVAL_HOURS * 3600)


async def _auto_report_loop():
    """After each scan, auto-generate reports for the top 5 scoring stocks if not cached."""
    while True:
        await asyncio.sleep(300)  # Check every 5 minutes
        top = _state["last_suggestions"][:5]
        for stock in top:
            ticker = stock["ticker"]
            cached = load_cached_report(ticker)
            if cached is None:
                logger.info(f"Auto-generating report for top pick: {ticker}")
                try:
                    await asyncio.get_event_loop().run_in_executor(
                        None, generate_report, ticker, False
                    )
                except Exception as e:
                    logger.warning(f"Auto-report failed for {ticker}: {e}")
                await asyncio.sleep(10)  # Pace API calls


@asynccontextmanager
async def lifespan(app: FastAPI):
    if RH_USERNAME and RH_PASSWORD:
        result = rh.login(RH_USERNAME, RH_PASSWORD)
        if result["success"]:
            logger.info("Auto-logged in to Robinhood")
        else:
            logger.warning(f"Auto-login failed: {result['error']}")

    scan_task = asyncio.create_task(_scan_loop())
    ai_task = asyncio.create_task(_ai_loop())
    report_task = asyncio.create_task(_auto_report_loop())
    yield
    scan_task.cancel()
    ai_task.cancel()
    report_task.cancel()


# ─── App ─────────────────────────────────────────────────────────────────────

app = FastAPI(title="Stock Suggester", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── Models ──────────────────────────────────────────────────────────────────

class LoginRequest(BaseModel):
    username: str
    password: str
    mfa_code: Optional[str] = None

class BatchReportRequest(BaseModel):
    tickers: Optional[list[str]] = None
    top_n: int = 5

# ─── Routes ──────────────────────────────────────────────────────────────────

@app.get("/status")
def get_status():
    return {
        **_state,
        "robinhood_connected": rh.is_authenticated(),
        "account": rh.get_account_info() if rh.is_authenticated() else {},
        "weights": load_weights(),
        "cached_reports": len(list_cached_reports()),
    }


@app.post("/auth/login")
def login(body: LoginRequest):
    result = rh.login(body.username, body.password, body.mfa_code)
    if not result["success"]:
        raise HTTPException(status_code=401, detail=result["error"])
    return {"ok": True, "username": body.username}


@app.post("/auth/logout")
def logout():
    rh.logout()
    return {"ok": True}


@app.get("/auth/status")
def auth_status():
    return {
        "authenticated": rh.is_authenticated(),
        "account": rh.get_account_info() if rh.is_authenticated() else {},
    }


@app.get("/stocks/suggestions")
def get_suggestions(limit: int = 100):
    suggestions = _state["last_suggestions"][:limit]
    # Annotate whether a report exists
    cached_tickers = {r["ticker"] for r in list_cached_reports()}
    for s in suggestions:
        s["has_report"] = s["ticker"] in cached_tickers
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
    return {
        "batches": history[-limit:][::-1],
        "total_batches": len(history),
    }


# ─── Research Report Routes ───────────────────────────────────────────────────

@app.get("/research/reports")
def list_reports():
    """List metadata for all cached research reports."""
    return {"reports": list_cached_reports()}


@app.get("/research/report/{ticker}")
def get_report(ticker: str):
    """Return full cached report for a ticker, or 404 if not generated yet."""
    report = load_cached_report(ticker.upper())
    if not report:
        raise HTTPException(status_code=404, detail=f"No report for {ticker}. POST /research/generate/{ticker} to create one.")
    return report


@app.post("/research/generate/{ticker}")
async def generate_report_endpoint(ticker: str, force: bool = Query(False)):
    """Generate or refresh a research report for a single ticker."""
    ticker = ticker.upper()
    report = await asyncio.get_event_loop().run_in_executor(
        None, generate_report, ticker, force
    )
    if report is None:
        raise HTTPException(
            status_code=503,
            detail="Report generation failed. Check ANTHROPIC_API_KEY and ticker validity."
        )
    return report


@app.post("/research/generate-batch")
async def generate_batch(body: BatchReportRequest):
    """
    Generate reports for specified tickers or the top N suggestions.
    Runs asynchronously — use /research/reports to check progress.
    """
    if body.tickers:
        tickers = [t.upper() for t in body.tickers]
    else:
        tickers = [s["ticker"] for s in _state["last_suggestions"][:body.top_n]]

    if not tickers:
        return {"ok": False, "message": "No tickers available. Run a scan first."}

    async def _run_batch():
        for t in tickers:
            try:
                await asyncio.get_event_loop().run_in_executor(None, generate_report, t, False)
                await asyncio.sleep(5)
            except Exception as e:
                logger.warning(f"Batch report failed for {t}: {e}")

    asyncio.create_task(_run_batch())
    return {"ok": True, "message": f"Generating reports for: {tickers}", "count": len(tickers)}


# ─── AI Routes ───────────────────────────────────────────────────────────────

@app.get("/ai/insights")
def get_insights(limit: int = 20):
    insights = load_ai_insights()
    return {
        "insights": insights[-limit:][::-1],
        "total": len(insights),
        "last_run_at": _state["ai_last_run_at"],
        "run_count": _state["ai_run_count"],
    }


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
