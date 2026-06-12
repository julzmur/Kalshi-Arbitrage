"""
Technical indicators computed from yfinance OHLCV data.
Covers: RSI, MACD, Bollinger Bands, SMA 20/50/200, Stochastic,
volume analysis, price changes, and trend classification.
"""

import numpy as np
import pandas as pd
from typing import Optional


def _ema(series: pd.Series, span: int) -> pd.Series:
    return series.ewm(span=span, adjust=False).mean()


def compute_technicals(hist: pd.DataFrame) -> dict:
    """
    Given a yfinance history DataFrame (daily OHLCV), return a dict
    of all technical indicators for the most recent bar.
    """
    if hist is None or len(hist) < 5:
        return {}

    close = hist["Close"].dropna()
    high  = hist["High"].dropna()
    low   = hist["Low"].dropna()
    vol   = hist["Volume"].dropna()
    current = float(close.iloc[-1])

    def safe(val, dec=2):
        try:
            v = float(val)
            return None if np.isnan(v) else round(v, dec)
        except Exception:
            return None

    # ── RSI (14) ───────────────────────────────────────────────────────────
    delta = close.diff()
    gain = delta.clip(lower=0).rolling(14).mean()
    loss = (-delta.clip(upper=0)).rolling(14).mean()
    rs = gain / loss.replace(0, np.nan)
    rsi_series = 100 - (100 / (1 + rs))
    rsi = safe(rsi_series.iloc[-1], 1)

    # ── MACD (12, 26, 9) ───────────────────────────────────────────────────
    ema12 = _ema(close, 12)
    ema26 = _ema(close, 26)
    macd_line   = ema12 - ema26
    macd_signal = _ema(macd_line, 9)
    macd_hist   = macd_line - macd_signal

    macd        = safe(macd_line.iloc[-1], 4)
    macd_sig    = safe(macd_signal.iloc[-1], 4)
    macd_histo  = safe(macd_hist.iloc[-1], 4)
    # Bullish crossover: histogram positive AND expanding
    macd_bullish = (
        len(macd_hist) >= 2
        and float(macd_hist.iloc[-1]) > 0
        and float(macd_hist.iloc[-1]) > float(macd_hist.iloc[-2])
    )

    # ── Moving averages ────────────────────────────────────────────────────
    sma20  = safe(close.rolling(20).mean().iloc[-1])
    sma50  = safe(close.rolling(50).mean().iloc[-1])
    sma200 = safe(close.rolling(200).mean().iloc[-1])
    ema9   = safe(_ema(close, 9).iloc[-1])

    # ── Bollinger Bands (20, 2σ) ───────────────────────────────────────────
    bb_mid = close.rolling(20).mean()
    bb_std = close.rolling(20).std()
    bb_upper = (bb_mid + 2 * bb_std).iloc[-1]
    bb_lower = (bb_mid - 2 * bb_std).iloc[-1]
    bb_pct   = (current - float(bb_lower)) / (float(bb_upper) - float(bb_lower)) if float(bb_upper) != float(bb_lower) else 0.5

    # ── Stochastic (14, 3) ─────────────────────────────────────────────────
    lo14 = low.rolling(14).min()
    hi14 = high.rolling(14).max()
    stoch_k = 100 * (close - lo14) / (hi14 - lo14 + 1e-10)
    stoch_d = stoch_k.rolling(3).mean()
    stoch_k_val = safe(stoch_k.iloc[-1], 1)
    stoch_d_val = safe(stoch_d.iloc[-1], 1)

    # ── Volume ─────────────────────────────────────────────────────────────
    avg_vol_30 = float(vol.tail(30).mean())
    today_vol  = float(vol.iloc[-1])
    vol_ratio  = round(today_vol / avg_vol_30, 2) if avg_vol_30 > 0 else None

    # ── Price changes ──────────────────────────────────────────────────────
    def pct_change(n):
        return safe((current / float(close.iloc[-n]) - 1) * 100, 2) if len(close) >= n else None

    chg_1d = pct_change(2)
    chg_1w = pct_change(6)
    chg_1m = pct_change(22)
    chg_3m = pct_change(66)

    # ── Trend classification ───────────────────────────────────────────────
    if sma50 and sma200:
        if current > sma50 > sma200:
            trend = "bullish"
        elif current < sma50 < sma200:
            trend = "bearish"
        elif current > sma200:
            trend = "recovery"
        else:
            trend = "downtrend"
    else:
        trend = "unknown"

    # ── Signal summary ─────────────────────────────────────────────────────
    bullish_signals, bearish_signals = [], []
    if rsi and rsi < 30:  bullish_signals.append("RSI oversold")
    if rsi and rsi > 70:  bearish_signals.append("RSI overbought")
    if macd_bullish:      bullish_signals.append("MACD crossover")
    if macd and macd_sig and macd and macd < macd_sig: bearish_signals.append("MACD bearish")
    if sma50 and current > sma50:  bullish_signals.append("Above SMA50")
    if sma200 and current > sma200: bullish_signals.append("Above SMA200")
    if sma50 and current < sma50:  bearish_signals.append("Below SMA50")
    if bb_pct < 0.1:  bullish_signals.append("Near lower BB")
    if bb_pct > 0.9:  bearish_signals.append("Near upper BB")
    if stoch_k_val and stoch_k_val < 20: bullish_signals.append("Stochastic oversold")
    if stoch_k_val and stoch_k_val > 80: bearish_signals.append("Stochastic overbought")
    if vol_ratio and vol_ratio > 2.0:     bullish_signals.append("High volume surge")

    return {
        "rsi": rsi,
        "macd": macd,
        "macd_signal": macd_sig,
        "macd_histogram": macd_histo,
        "macd_bullish": macd_bullish,
        "sma20": sma20,
        "sma50": sma50,
        "sma200": sma200,
        "ema9": ema9,
        "above_sma20":  sma20  is not None and current > sma20,
        "above_sma50":  sma50  is not None and current > sma50,
        "above_sma200": sma200 is not None and current > sma200,
        "bb_upper": safe(bb_upper),
        "bb_lower": safe(bb_lower),
        "bb_pct":   round(bb_pct, 3),
        "stoch_k": stoch_k_val,
        "stoch_d": stoch_d_val,
        "vol_ratio": vol_ratio,
        "avg_vol_30d": int(avg_vol_30),
        "chg_1d_pct": chg_1d,
        "chg_1w_pct": chg_1w,
        "chg_1m_pct": chg_1m,
        "chg_3m_pct": chg_3m,
        "trend": trend,
        "bullish_signals": bullish_signals,
        "bearish_signals": bearish_signals,
        "signal_score": len(bullish_signals) - len(bearish_signals),
    }
