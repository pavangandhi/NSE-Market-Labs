"""Point lab/bars at India or US data before setup or backtest runs."""
import threading
from contextlib import contextmanager

import lab.bars as B
from sm import market as M_in

ENV_LOCK = threading.RLock()


def _configure(mid: str):
    if mid == "in":
        B._clock = M_in  # noqa: SLF001
        B.ROOT = M_in.DATA / "bars"
        B.INDICES = dict(B._INDICES_IN)
        B._SUFFIX = ".NS"
        B._SESSION = (555, 930)
        return
    from markets.clock import Clock
    from markets.profiles import PROFILES

    prof = PROFILES["us"]
    clk = Clock(prof["tz"], prof["data_dir"], open_hm=prof["session"][0], close_hm=prof["session"][1],
                extended=prof.get("session_extended"))
    B._clock = clk  # noqa: SLF001
    B.ROOT = prof["data_dir"] / "bars"
    B.INDICES = {"SPX": "^GSPC", "NASDAQ": "^IXIC", "DOW": "^DJI"}
    B._SUFFIX = ""
    B._SESSION = (clk._open, clk._close)  # noqa: SLF001 — regular hours for strategy lab bars


def apply(market_id: str):
    mid = (market_id or "in").lower()
    with ENV_LOCK:
        _configure(mid)
    return mid


@contextmanager
def market_context(market_id: str):
    """Hold lab bar paths stable for the whole block (required under ThreadingHTTPServer)."""
    with ENV_LOCK:
        _configure((market_id or "in").lower())
        yield