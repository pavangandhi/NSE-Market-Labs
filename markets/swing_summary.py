"""Per-market Swing Lab summary: JSON backtest + cached live radar scan."""
import json
import threading
import time

_LIVE = {"mid": None, "t": 0, "data": None}
_SCANNING = set()


def _relable_us_profile(profile):
    out = {}
    for title, rows in profile.items():
        t = title.replace("Nifty", "S&P").replace("₹", "$")
        out[t] = [{"k": str(r["k"]).replace("₹", "$").replace("Nifty", "S&P"), **{x: r[x] for x in r if x != "k"}} for r in rows]
    return out


def _live_path(profile):
    return profile["data_dir"] / "swing_live.json"


def _scan_live(mid, log=print):
    from lab.market_env import apply
    from lab import swing_live as SL

    apply(mid)
    t0 = time.time()
    SL.scan(log)
    log(f"swing radar ({mid}): {time.time() - t0:.0f}s")
    return SL.STATE.get("live")


def _persist_live(profile, live):
    if not live:
        return
    try:
        _live_path(profile).write_text(json.dumps(live))
    except Exception:
        pass


def _load_disk_live(profile, max_age=3600):
    p = _live_path(profile)
    if not p.exists() or time.time() - p.stat().st_mtime > max_age:
        return None
    try:
        return json.loads(p.read_text())
    except Exception:
        return None


def start_swing_scan(profile, log=print):
    """Background radar scan (call once per market at boot)."""
    mid = profile["id"]
    if mid in _SCANNING:
        return

    def work():
        _SCANNING.add(mid)
        try:
            live = _scan_live(mid, log)
            _LIVE["mid"] = mid
            _LIVE["data"] = live
            _LIVE["t"] = time.time()
            _persist_live(profile, live)
        except Exception as e:
            log(f"swing scan ({mid}): {e}")
        finally:
            _SCANNING.discard(mid)

    threading.Thread(target=work, daemon=True, name=f"swing-{mid}").start()


def make_swing(profile):
    path = profile["data_dir"] / "swing_summary.json"
    label = profile["label"]
    mid = profile["id"]

    class SW:
        @staticmethod
        def summary():
            if not path.exists():
                from lab import swing as S
                start_swing_scan(profile)
                return {
                    "error": f"Swing Lab backtest for {label} is still building (first run can take 10–20 minutes). Radar scan runs in the background.",
                    "list": list(S.STRATS),
                    "exits": {},
                    "profile": {},
                    "building": True,
                }
            s = json.loads(path.read_text())
            from lab.market_env import apply
            from lab import swing as S
            from lab import swing_live as SL

            apply(mid)
            s["list"] = list(S.STRATS)
            s["exits"] = SL.EXIT_NAMES

            if mid == "us":
                s["profile"] = _relable_us_profile(s.get("profile") or {})

            stale = _LIVE["mid"] != mid or time.time() - _LIVE["t"] > 600
            if stale:
                disk = _load_disk_live(profile)
                if disk:
                    _LIVE.update(mid=mid, data=disk, t=time.time())
                elif mid not in _SCANNING:
                    start_swing_scan(profile)
            s["live"] = _LIVE["data"] if _LIVE["mid"] == mid else _load_disk_live(profile)
            return s

        @staticmethod
        def trades_for(sym, strat=None, exit_mode=None):
            from lab.market_env import apply
            from lab import swing_live as SL

            apply(mid)
            return SL.trades_for(sym, strat, exit_mode)

    return SW