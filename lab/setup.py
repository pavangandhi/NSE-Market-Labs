"""First-time setup: download the daily price history and run the swing backtest on YOUR computer, so the
Swing Lab, the stock radar and the charts' swing trades have something to show.

    python -m lab.setup              # India only (legacy default)
    python -m lab.setup --all        # India + United States (what install.bat runs)
    python -m lab.setup --market us  # United States only
    python -m lab.setup --intraday   # also 5-minute / hourly data and intraday research (much longer)

Run it again any time to refresh."""
import sys
import time

from . import bars as B
from .market_env import apply


def _run_market(market: str, intraday: bool, *, force: bool) -> None:
    apply(market)
    label = market.upper()
    syms = list(B.INDICES) + B.universe()
    fresh = 0 if force else 12
    print(f"\n=== Market: {label} ===", flush=True)
    print(f"1/3  downloading daily history for {len(syms)} symbols...", flush=True)
    B.fetch_all(syms, tfs=("1d",) + (("5m", "60m") if intraday else ()), fresh_hours=fresh, market_id=market,
                 log=lambda m: print("     " + m, flush=True))
    print("2/3  running the swing backtest...", flush=True)
    from . import swing
    t = swing.run_all()
    print(f"     {len(t):,} simulated trades", flush=True)
    print("3/3  building the Swing Lab summary...", flush=True)
    from . import swing_live
    swing_live.build_summary()
    if intraday:
        print("     intraday research (5-minute and hourly grids)...", flush=True)
        from . import engine as E, report
        for tf in ("5m", "60m"):
            ss = sorted(p.stem for p in (B.ROOT / tf).glob("*.pkl"))
            E.run_all(ss, tf).to_pickle(B.ROOT.parent / f"trades_{tf}.pkl")
        report.build()
    print(f"{label} setup done.", flush=True)


def main():
    t0 = time.time()
    argv = list(sys.argv[1:])
    intraday = "--intraday" in argv
    force = "--force" in argv
    if intraday:
        argv.remove("--intraday")
    if force:
        argv.remove("--force")
    if "--all" in argv:
        argv.remove("--all")
        markets = ["in", "us"]
    elif "--market" in argv:
        i = argv.index("--market")
        markets = [argv[i + 1]]
        argv.pop(i)
        argv.pop(i)
    else:
        markets = ["in"]
    for market in markets:
        _run_market(market, intraday, force=force)
    print(f"\nAll setup finished in {round((time.time() - t0) / 60)} min.", flush=True)
    print("Start the dashboard with run.bat (Windows) or ./run.sh (Mac/Linux).", flush=True)


if __name__ == "__main__":
    main()