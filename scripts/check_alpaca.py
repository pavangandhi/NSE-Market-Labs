"""Quick Alpaca connectivity check (no secrets printed)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from markets.feeds.config import load_us_feed_config
from markets.feeds.provider import us_feed_provider
from markets.profiles import PROFILES
from markets.clock import Clock


def main():
    prof = PROFILES["us"]
    cfg = load_us_feed_config(prof["data_dir"])
    kid = bool(cfg.get("alpaca_key_id"))
    sec = bool(cfg.get("alpaca_secret_key"))
    print("feed", cfg.get("us_feed"), "keys", kid and sec)
    if not (kid and sec):
        return 1
    clk = Clock(prof["tz"], prof["data_dir"], open_hm=prof["session"][0], close_hm=prof["session"][1],
                extended=prof.get("session_extended"))
    p = us_feed_provider(prof, clk)
    print("provider", p.name)
    if p.name == "alpaca":
        st = p.verify_paper_account()
        print("paper_api", "ok" if st else "fail")
    g = p.spark_batch(["AAPL", "^GSPC"])
    a = g.get("AAPL") or {}
    ix = g.get("^GSPC") or {}
    cl = a.get("closes")
    nb = len(cl) if cl is not None else 0
    print("AAPL ltp", a.get("ltp"), "bars", nb)
    print("SPX ltp", ix.get("ltp"), "source", "yahoo_fallback" if ix.get("ltp") else "missing")
    return 0 if a.get("ltp") else 2


if __name__ == "__main__":
    raise SystemExit(main())