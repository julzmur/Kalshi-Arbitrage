"""
Robinhood client wrapper using robin_stocks.
Manages authentication state and exposes watchlist + holdings data.
"""

import logging
from typing import Optional

logger = logging.getLogger(__name__)

# Module-level auth state (robin_stocks stores session globally)
_authenticated = False
_username: Optional[str] = None


def login(username: str, password: str, mfa_code: Optional[str] = None) -> dict:
    """
    Authenticate with Robinhood. Returns {"success": bool, "error": str|None}.
    MFA code is required if 2FA is enabled on the account.
    """
    global _authenticated, _username
    try:
        import robin_stocks.robinhood as rh

        kwargs = {"store_session": False}  # Don't persist to disk
        if mfa_code:
            kwargs["mfa_code"] = mfa_code

        result = rh.login(username, password, **kwargs)

        if result and isinstance(result, dict) and result.get("access_token"):
            _authenticated = True
            _username = username
            logger.info(f"Robinhood auth succeeded for {username}")
            return {"success": True, "error": None}
        else:
            logger.warning(f"Robinhood auth failed: unexpected result {result}")
            return {"success": False, "error": "Login failed — check credentials or MFA code"}

    except Exception as e:
        logger.error(f"Robinhood login error: {e}")
        return {"success": False, "error": str(e)}


def logout():
    global _authenticated, _username
    try:
        import robin_stocks.robinhood as rh
        rh.logout()
    except Exception:
        pass
    _authenticated = False
    _username = None


def is_authenticated() -> bool:
    return _authenticated


def get_watchlist_tickers() -> list[str]:
    """Return all tickers from the user's Robinhood watchlists."""
    if not _authenticated:
        return []
    try:
        import robin_stocks.robinhood as rh
        my_list = rh.account.get_watchlist_by_name("My First List", info="symbol")
        if not my_list:
            # Fallback: get all watchlists
            watchlists = rh.account.get_all_watchlists(info="symbol")
            my_list = watchlists if watchlists else []
        return [t for t in (my_list or []) if t]
    except Exception as e:
        logger.warning(f"Failed to fetch watchlist: {e}")
        return []


def get_holdings_tickers() -> list[str]:
    """Return tickers of stocks currently held in Robinhood."""
    if not _authenticated:
        return []
    try:
        import robin_stocks.robinhood as rh
        holdings = rh.account.build_holdings()
        return list(holdings.keys()) if holdings else []
    except Exception as e:
        logger.warning(f"Failed to fetch holdings: {e}")
        return []


def get_portfolio_tickers() -> list[str]:
    """Combine watchlist + holdings into a deduplicated list."""
    seen = set()
    result = []
    for t in get_watchlist_tickers() + get_holdings_tickers():
        if t and t not in seen:
            seen.add(t)
            result.append(t)
    return result


def get_account_info() -> dict:
    """Return basic account info (cash, portfolio value) or empty dict on error."""
    if not _authenticated:
        return {}
    try:
        import robin_stocks.robinhood as rh
        profile = rh.profiles.load_portfolio_profile()
        return {
            "equity": profile.get("equity"),
            "extended_hours_equity": profile.get("extended_hours_equity"),
            "cash": profile.get("withdrawable_amount"),
        }
    except Exception as e:
        logger.warning(f"Failed to fetch account info: {e}")
        return {}
