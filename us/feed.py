"""Smart Money tape for S&P 500 (Yahoo spark, US session)."""
import json
import threading
import time
import urllib.parse
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from markets.profiles import yahoo_symbol
from sm import smc
from . import universe as U

SPARK = "https://query2.finance.yahoo.com/v7/finance/spark?symbols={}&range=1d&interval=1m"

M = None
PROF = None
INDICES = {}
ORIGIN = pd.Timestamp("2000-01-03 14:30", tz="UTC")
STATE = {"stocks": {}, "indices": {}, "meta": {}, "daily": {}, "daily_idx": {}, "industry": {}, "trail": {},
         "time": None, "errors": 0, "slow_until": 0}
GOT, LOCK = {}, threading.Lock()


def bind(prof, clock):
    global M, PROF, INDICES
    PROF, M = prof, clock
    INDICES = dict(prof["sm_indices"])


def sector_of(sym, industry):
    return (U.U["cls"].get(sym) or {}).get("sector") or industry or "Other"


def sym_list():
    return dict(U.U["list"])


def spark(symbols):
    out = {}
    d = json.loads(M.get(SPARK.format(",".join(urllib.parse.quote(s) for s in symbols))))
    for res in d["spark"]["result"]:
        r = (res.get("response") or [None])[0]
        if not r or not r.get("timestamp"):
            continue
        s = pd.Series(r["indicators"]["quote"][0]["close"], index=pd.to_datetime(r["timestamp"], unit="s", utc=True)).dropna()
        m = r["meta"]
        out[res["symbol"]] = {"closes": s, "ltp": m.get("regularMarketPrice"), "prev": m.get("chartPreviousClose"),
                              "time": m.get("regularMarketTime")}
    return out


def fetch(ysyms):
    for i in range(0, len(ysyms), 20):
        try:
            GOT.update(spark(ysyms[i:i + 20]))
            STATE["errors"] = 0
        except Exception as e:
            STATE["errors"] += 1
            if "429" in str(e):
                STATE["slow_until"] = time.time() + 120
                return
        time.sleep(0.08)


def daily_bars(y, rng="3mo"):
    d = M.get_json(f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(y)}?interval=1d&range={rng}")["chart"]["result"][0]
    o = d["indicators"]["quote"][0]
    return pd.DataFrame({k: o[k] for k in ("open", "high", "low", "close", "volume")},
                        index=pd.to_datetime(d["timestamp"], unit="s", utc=True)).dropna(subset=["close"])


def load_daily(symbols, log=print):
    out, today = {}, M.now().date()
    for i, s in enumerate(symbols):
        try:
            df = daily_bars(yahoo_symbol(PROF, s))
            past = df[[t.tz_convert(M.TZ).date() < today for t in df.index]]
            if len(past) >= 15:
                rng = (past["high"] - past["low"]) / past["close"] * 100
                out[s] = {"pdh": float(past["high"].iloc[-1]), "pdl": float(past["low"].iloc[-1]),
                          "pdc": float(past["close"].iloc[-1]), "range": float(rng.iloc[-20:].mean())}
        except Exception:
            pass
        if i % 50 == 0:
            log(f"US daily levels {i}/{len(symbols)}")
        time.sleep(0.15)
    return out


def bars5(closes, open_px=None):
    if closes is None or len(closes) == 0:
        return None
    df = closes.resample("5min", origin=ORIGIN).agg(["first", "max", "min", "last"]).dropna()
    df.columns = ["open", "high", "low", "close"]
    if open_px and len(df):
        df.iloc[0, 0] = open_px
        df.iloc[0, 1] = max(df.iloc[0, 1], open_px)
        df.iloc[0, 2] = min(df.iloc[0, 2], open_px)
    df["volume"] = 0.0
    return df


def path(closes, base):
    if closes is None or not base:
        return []
    mins, _ = M.session_minutes(closes.index)
    span = M.session_span
    return [[int(a), round(float(b), 3)] for a, b in zip(mins, (closes.values / base - 1) * 100) if 0 <= a <= span]


def _read(df, daily=None):
    try:
        r = smc.read(df, 2, daily) if df is not None and len(df) >= 12 else None
    except Exception:
        return None
    if not r:
        return None
    st = r["structure"]["last"]
    return {"struct": st and {"type": st["type"], "dir": st["dir"], "time": st["time"]},
            "ob": (r["order_blocks"] or [None])[0], "fvg": (r["fvgs"] or [None])[0], "liq": r["liquidity"],
            "ev": [[int(M.session_minutes(pd.DatetimeIndex([pd.Timestamp(e["time"], unit="s", tz="UTC")]))[0][0]), 1 if e["dir"] == "bull" else -1]
                   for e in r["chart"]["events"] if e["time"] >= int(df.index[0].timestamp())]}


def cycle(stocks_too, structure):
    meta = STATE["meta"]
    syms = list(meta)
    fetch(([yahoo_symbol(PROF, s) for s in syms] if stocks_too else []) + list(INDICES.values()))
    now_m = M.minute_now()
    max_m = M.session_span
    if stocks_too:
        stocks = {}
        for s in syms:
            y = yahoo_symbol(PROF, s)
            g, info, dly = GOT.get(y), meta[s], STATE["daily"].get(s)
            ltp = (g or {}).get("ltp")
            prev = (g or {}).get("prev")
            cl = g["closes"] if g else None
            opn = float(cl.iloc[0]) if cl is not None and len(cl) else None
            if not (ltp and prev and opn):
                continue
            fo = (ltp / opn - 1) * 100
            ind = info.get("industry", "")
            row = {"sym": s, "name": info["name"], "sector": sector_of(s, ind), "ltp": round(ltp, 2), "pct": round((ltp / prev - 1) * 100, 2),
                   "from_open": round(fo, 2), "disp": round(fo / ((dly or {}).get("range") or 2.0), 2), "path": path(cl, opn),
                   "value_cr": 0, "ffmc": (U.U["cls"].get(s) or {}).get("mcap") or 0}
            b = bars5(cl, opn)
            if b is not None:
                row["bars"] = [[round(float(x), 2) for x in r] for r in b[["open", "high", "low", "close"]].values]
            if dly:
                row["pdh"], row["pdl"] = round(dly["pdh"], 2), round(dly["pdl"], 2)
            old = STATE["stocks"].get(s, {})
            if structure or "read" not in old:
                rd = _read(b)
                row["read"] = rd and {k: rd[k] for k in ("struct", "ob", "fvg", "ev")}
            else:
                row["read"] = old.get("read")
            p = row["path"]
            row["trail"] = next((v for m, v in reversed(p) if m <= now_m - 15), None) if p and now_m >= 0 else None
            stocks[s] = row
        bull = sorted([r for r in stocks.values() if r["from_open"] > 0], key=lambda r: -r["disp"])
        bear = sorted([r for r in stocks.values() if r["from_open"] <= 0], key=lambda r: r["disp"])
        for i, r in enumerate(bull):
            r["rank"], r["side"] = i + 1, "bull"
        for i, r in enumerate(bear):
            r["rank"], r["side"] = i + 1, "bear"
    else:
        stocks = STATE["stocks"]
    idx = {}
    for k, y in INDICES.items():
        g = GOT.get(y)
        if not g or not g["ltp"]:
            continue
        cl = g["closes"]
        base = float(cl.iloc[0]) if len(cl) else g["ltp"]
        b = bars5(cl, base)
        old = STATE["indices"].get(k, {})
        rd = _read(b, STATE["daily_idx"].get(k)) if structure or not old.get("read") else old.get("read")
        idx[k] = {"ltp": round(g["ltp"], 2), "pct": round((g["ltp"] / g["prev"] - 1) * 100, 2) if g["prev"] else None,
                  "from_open": round((g["ltp"] / base - 1) * 100, 2), "path": path(cl, base),
                  "bars": [[round(float(x), 2) for x in r] for r in b[["open", "high", "low", "close"]].values] if b is not None else [],
                  "read": rd, "expiry": None, "delay": int(time.time() - g["time"]) if g.get("time") else None}
    with LOCK:
        STATE.update(stocks=stocks, indices=idx, time=datetime.now(timezone.utc).isoformat(timespec="seconds"))


def snapshot(paths=True):
    with LOCK:
        stocks = list(STATE["stocks"].values())
        idx = dict(STATE["indices"])
    if not paths:
        stocks = [{k: v for k, v in r.items() if k != "path"} for r in stocks]
    secs = {}
    for r in stocks:
        secs.setdefault(r["sector"], []).append(r)
    sectors = sorted([{"name": k, "pct": round(float(np.mean([r["pct"] for r in v if r["pct"] is not None])), 2) if v else 0,
                       "up": sum(r["pct"] > 0 for r in v), "down": sum(r["pct"] < 0 for r in v), "n": len(v)} for k, v in secs.items()],
                     key=lambda s: -s["pct"])
    return {"time": STATE["time"], "market": M.market_status(), "errors": STATE["errors"], "indices": idx, "stocks": stocks,
            "sectors": sectors, "bull": [r["sym"] for r in sorted(stocks, key=lambda r: r.get("rank", 999)) if r.get("side") == "bull"],
            "bear": [r["sym"] for r in sorted(stocks, key=lambda r: r.get("rank", 999)) if r.get("side") == "bear"]}


def quote(sym):
    y = INDICES.get(sym) or yahoo_symbol(PROF, sym)
    m = M.get_json(f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(y)}?interval=1m&range=1d", 8)["chart"]["result"][0]["meta"]
    return {"ltp": m.get("regularMarketPrice"), "time": m.get("regularMarketTime"), "prev": m.get("chartPreviousClose")}


def chart(sym, tf="5m"):
    rng = {"1m": "5d", "5m": "1mo", "15m": "60d", "60m": "2y", "1d": "5y"}[tf]
    y = INDICES.get(sym) or yahoo_symbol(PROF, sym)
    d = M.get_json(f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(y)}?interval={tf}&range={rng}")["chart"]["result"][0]
    o = d["indicators"]["quote"][0]
    df = pd.DataFrame({k: o[k] for k in ("open", "high", "low", "close", "volume")},
                      index=pd.to_datetime(d["timestamp"], unit="s", utc=True)).dropna(subset=["open", "high", "low", "close"])
    df["volume"] = df["volume"].fillna(0)
    daily = None
    if tf != "1d":
        try:
            daily = daily_bars(y)
        except Exception:
            pass
    rd = smc.read(df, 2 if tf in ("1m", "5m") else 3, daily) if len(df) >= 30 else None
    m = d["meta"]
    return {"sym": sym, "tf": tf, "ltp": m.get("regularMarketPrice"), "prev": m.get("chartPreviousClose"),
            "candles": [{"time": int(t.timestamp()), "open": r.open, "high": r.high, "low": r.low, "close": r.close, "volume": r.volume}
                        for t, r in df.iterrows()], "read": rd}


def run(log=print):
    last = {"day": None, "stocks": 0, "struct": 0}
    while True:
        try:
            today = M.now().date()
            if last["day"] != today:
                STATE["meta"] = {s: {"name": c.get("name") or s, "industry": c.get("industry") or ""}
                                 for s, c in sym_list().items()}
                last["day"] = today
                log(f"{len(STATE['meta'])} S&P stocks; loading daily levels")
                STATE["daily_idx"] = {}
                for k, y in INDICES.items():
                    try:
                        STATE["daily_idx"][k] = daily_bars(y)
                    except Exception:
                        pass
                cycle(True, True)
                STATE["daily"] = load_daily(list(STATE["meta"]), log)
            live = M.is_open()
            slow = time.time() < STATE["slow_until"]
            every = 20 if live and not slow else 120 if live else 300
            if time.time() - last["stocks"] >= every:
                st = time.time() - last["struct"] >= 90
                cycle(True, st)
                last["stocks"] = time.time()
                if st:
                    last["struct"] = time.time()
            elif live and not slow:
                cycle(False, False)
        except Exception as e:
            log(f"us feed: {e}")
        time.sleep(4 if M.is_open() else 60)