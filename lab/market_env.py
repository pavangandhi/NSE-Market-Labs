"""Point lab/bars at India or US data before setup or backtest runs."""
from pathlib import Path

import lab.bars as B
from sm import market as M_in


def apply(market_id: str):
    mid = (market_id or "in").lower()
    if mid == "in":
        B._clock = M_in  # noqa: SLF001
        B.ROOT = M_in.DATA / "bars"
        B.INDICES = dict(B._INDICES_IN)
        B._SUFFIX = ".NS"
        B._SESSION = (555, 930)
        return mid
    from markets.clock import Clock
    from markets.profiles import PROFILES

    prof = PROFILES["us"]
    clk = Clock(prof["tz"], prof["data_dir"], open_hm=prof["session"][0], close_hm=prof["session"][1])
    B._clock = clk  # noqa: SLF001
    B.ROOT = prof["data_dir"] / "bars"
    B.INDICES = {"SPX": "^GSPC", "NASDAQ": "^IXIC", "DOW": "^DJI"}
    B._SUFFIX = ""
    B._SESSION = (clk._open, clk._close)  # noqa: SLF001
    return mid