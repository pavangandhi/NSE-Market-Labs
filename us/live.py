"""Live sector map for US markets (Yahoo spark + ETF proxies)."""
import json
import threading
import time
import urllib.parse
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from markets.profiles import yahoo_symbol
from . import universe as U

SPARK = "https://query2.finance.yahoo.com/v7/finance/spark?symbols={}&range=1d&interval=1m"
DAYS = None
S = {"indices": {}, "stocks": {}, "members": {}, "spark": {}, "focus": [], "focus_until": 0, "day": {"snaps": []},
     "time": None, "errors": 0, "slow_until": 0}
LOCK = threading.Lock()
M = None
PROF = None


def bind(prof, clock):
    global M, PROF, DAYS
    PROF = prof
    M = clock
    DAYS = M.DATA / "days"
    DAYS.mkdir(exist_ok=True)


def spark(symbols):
    out = {}
    for i in range(0, len(symbols), 20):
        try:
            d = json.loads(M.get(SPARK.format(",".join(urllib.parse.quote(s) for s in symbols[i:i + 20]))))
        except Exception as e:
            S["errors"] += 1
            if "429" in str(e):
                S["slow_until"] = time.time() + 120
                break
            continue
        for res in d["spark"]["result"]:
            r = (res.get("response") or [None])[0]
            if not r or not r.get("timestamp"):
                continue
            m = r["meta"]
            cl = pd.Series(r["indicators"]["quote"][0]["close"], index=pd.to_datetime(r["timestamp"], unit="s", utc=True)).dropna()
            out[res["symbol"]] = {"ltp": m.get("regularMarketPrice"), "prev": m.get("chartPreviousClose"), "time": m.get("regularMarketTime"),
                                  "closes": cl}
        time.sleep(0.08)
    return out


def _refresh_members():
    mem = {}
    for sec in U.SECTORS:
        syms = U.members(sec)
        mem[sec["index"]] = {s: S["stocks"].get(s) or {"sym": s} for s in syms}
    S["members"] = mem


def _stock_row(sym, g, ykey):
    prev = g.get("prev")
    ltp = g.get("ltp")
    pct = round((ltp / prev - 1) * 100, 2) if ltp and prev else None
    c = U.U["cls"].get(sym, {})
    return {"sym": sym, "ltp": ltp, "pct": pct, "prev": prev, "open": ltp, "high": ltp, "low": ltp,
            "volume": 0, "value_cr": 0, "ffmc": c.get("mcap") or 0, "high52": c.get("high52"), "low52": c.get("low52"),
            "name": (c.get("name") or sym), "live": True}


def refresh_stocks(symbols):
    ys = [yahoo_symbol(PROF, s) for s in symbols]
    got = spark(ys)
    st = {}
    for sym in symbols:
        y = yahoo_symbol(PROF, sym)
        g = got.get(y)
        if g and g.get("ltp"):
            st[sym] = _stock_row(sym, g, y)
    S["stocks"].update(st)
    _refresh_members()


def focus(syms):
    S["focus"] = [s for s in syms if s in U.U["list"]][:120]
    S["focus_until"] = time.time() + 60


def price(sym):
    st = S["stocks"].get(sym) or {}
    y = yahoo_symbol(PROF, sym)
    g = S["spark"].get(y)
    if g and g["ltp"] and time.time() - (g.get("time") or 0) < 120:
        prev = st.get("prev") or g["prev"]
        return {**st, "ltp": g["ltp"], "pct": round((g["ltp"] / prev - 1) * 100, 2) if prev else st.get("pct"), "live": True}
    return st


def index_value(name):
    ix = dict(S["indices"].get(name) or {})
    y = U.YAHOO.get(name)
    g = S["spark"].get(y) if y else None
    if g and g["ltp"] and g["prev"]:
        ix.update(last=round(g["ltp"], 2), pct=round((g["ltp"] / g["prev"] - 1) * 100, 2), live=True)
    return ix


def _etf_meta(y):
    try:
        d = M.get_json(f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(y)}?interval=1d&range=1mo", 12)["chart"]["result"][0]
        m = d["meta"]
        last, prev = m.get("regularMarketPrice"), m.get("chartPreviousClose")
        return {"name": m.get("shortName") or y, "last": last, "pct": round((last / prev - 1) * 100, 2) if last and prev else None,
                "prev": prev, "pe": None, "w1": None, "m1": None}
    except Exception:
        return {"name": y}


def all_indices():
    out = {}
    for name, y in U.YAHOO.items():
        out[name] = _etf_meta(y)
    return out


def record():
    m = M.minute_now()
    if m < 0:
        return
    d = S["day"]
    if d["snaps"] and d["snaps"][-1]["m"] > m - 5:
        return
    bench = PROF["benchmark"]
    snap = {"m": m, "nifty": index_value(bench).get("pct"), "sec": {}}
    for sec in U.SECTORS:
        v = index_value(sec["index"]).get("pct")
        if v is not None:
            snap["sec"][sec["name"]] = v
    d["snaps"].append(snap)
    (DAYS / f"{M.now().date()}.json").write_text(json.dumps(d))


def run(log=print):
    last = {"idx": 0, "watch": 0, "members": 0, "fast": 0, "day": None}
    syms = sorted(U.U["list"].keys())
    while True:
        try:
            today = M.now().date()
            if last["day"] != today:
                p = DAYS / f"{today}.json"
                S["day"] = json.loads(p.read_text()) if p.exists() else {"snaps": []}
                last["day"] = today
            live = M.is_open()
            if time.time() - last["idx"] >= (60 if live else 600):
                S["indices"] = all_indices() or S["indices"]
                last["idx"] = time.time()
            if time.time() - last["watch"] >= (30 if live else 600):
                refresh_stocks(syms)
                last["watch"] = time.time()
            if time.time() - last["members"] >= 3600:
                _refresh_members()
                last["members"] = time.time()
            if time.time() > S["slow_until"] and (live or time.time() - last["fast"] > 300):
                ys = list(dict.fromkeys(U.YAHOO.values()))
                if time.time() < S["focus_until"]:
                    ys += [yahoo_symbol(PROF, s) for s in S["focus"]]
                got = spark(ys)
                with LOCK:
                    S["spark"].update(got)
                last["fast"] = time.time()
            record()
            S["time"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        except Exception as e:
            log(f"us live: {e}")
        time.sleep(5 if M.is_open() else 30)