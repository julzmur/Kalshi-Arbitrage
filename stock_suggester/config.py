import os
from dotenv import load_dotenv

load_dotenv()

# Robinhood credentials (can also be passed via API)
RH_USERNAME = os.getenv("RH_USERNAME", "")
RH_PASSWORD = os.getenv("RH_PASSWORD", "")

# Anthropic API key for self-improvement loop
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

# Scan settings
SCAN_INTERVAL_MINUTES = int(os.getenv("SCAN_INTERVAL_MINUTES", "30"))
AI_IMPROVEMENT_INTERVAL_HOURS = int(os.getenv("AI_IMPROVEMENT_INTERVAL_HOURS", "4"))

# How close to period low to flag as a buy (2% = within 2% of the period low)
LOW_THRESHOLD_PCT = float(os.getenv("LOW_THRESHOLD_PCT", "0.05"))

# Storage paths
DATA_DIR = os.getenv("DATA_DIR", "./data")
SUGGESTIONS_FILE = f"{DATA_DIR}/suggestions_history.json"
WEIGHTS_FILE = f"{DATA_DIR}/scoring_weights.json"
AI_INSIGHTS_FILE = f"{DATA_DIR}/ai_insights.json"

# Default scoring weights (can be updated by AI loop)
DEFAULT_WEIGHTS = {
    "1y": 0.50,
    "6m": 0.30,
    "1m": 0.20,
    "threshold_pct": 0.05,   # Flag stocks within this % of period low
    "min_composite_score": 0.30,  # Minimum composite score to include in suggestions
}

# Default stock universe (S&P 500 majors) used when not connected to Robinhood
DEFAULT_UNIVERSE = [
    "AAPL", "MSFT", "GOOGL", "AMZN", "NVDA", "META", "TSLA", "BRK-B", "UNH", "LLY",
    "JPM", "V", "XOM", "AVGO", "PG", "MA", "JNJ", "COST", "HD", "MRK",
    "ABBV", "CVX", "ORCL", "BAC", "PEP", "KO", "ADBE", "CRM", "TMO", "ACN",
    "MCD", "CSCO", "AMD", "LIN", "ABT", "TXN", "DHR", "PFE", "NEE", "NFLX",
    "INTC", "WMT", "PM", "DIS", "UPS", "RTX", "AMGN", "HON", "IBM", "GE",
    "CAT", "BA", "GS", "MS", "SPGI", "BLK", "AXP", "SYK", "ISRG", "ELV",
    "MMM", "DE", "NOW", "AMAT", "ADI", "LRCX", "KLAC", "MRVL", "MU", "QCOM",
    "F", "GM", "AAL", "DAL", "UAL", "LUV", "UBER", "LYFT", "ABNB", "DASH",
    "SQ", "PYPL", "COIN", "HOOD", "SOFI", "PLTR", "SNAP", "PINS", "SPOT", "RBLX",
    "NKE", "SBUX", "TGT", "LULU", "BABA", "JD", "PDD", "TSM", "ASML", "SAP",
]
