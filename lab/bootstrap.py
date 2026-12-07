"""Lightweight background warmup so charts and index intraday work without a full lab.setup."""
import threading

from markets.profiles import PROFILES

from .market_env import market_context


def warm_intraday_indices(market_id: str, log=print):
    """Download 5m (+ daily) for chart index symbols only — enough for trades overlay."""
    from . import bars as B

    mid = (market_id or "in").lower()
    prof = PROFILES[mid]
    syms = list(prof["sm_indices"].keys())
    if not syms:
        return
    log(f"lab warmup ({mid}): {', '.join(syms)} 5m from Yahoo")
    B.fetch_all(syms, tfs=("5m", "1d"), fresh_hours=6, market_id=mid,
                 log=lambda m: log(f"  {m}"))


_warm_started = False


def start_warm_all(log=print):
    """One background thread — IN then US — so lab/bars globals are never raced."""
    global _warm_started
    if _warm_started:
        return
    _warm_started = True

    def work():
        for mid in ("in", "us"):
            try:
                warm_intraday_indices(mid, log)
            except Exception as e:
                log(f"lab warmup ({mid}): {e}")

    threading.Thread(target=work, daemon=True, name="lab-warm").start()


def start_warm(market_id: str, log=print):
    """Deprecated: use start_warm_all once at boot."""
    start_warm_all(log)