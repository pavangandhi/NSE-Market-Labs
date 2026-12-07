"""S&P 500 universe with GICS sectors and Yahoo price history."""
import csv
import io
import json
import time
import urllib.parse

import numpy as np
import pandas as pd

from markets.profiles import yahoo_symbol

GICS_TO_NAME = {
    "Information Technology": "Technology",
    "Financials": "Financials",
    "Health Care": "Health Care",
    "Consumer Discretionary": "Consumer Disc.",
    "Consumer Staples": "Consumer Staples",
    "Energy": "Energy",
    "Industrials": "Industrials",
    "Materials": "Materials",
    "Real Estate": "Real Estate",
    "Communication Services": "Communication",
    "Utilities": "Utilities",
}

SECTORS = [
    {"name": "Technology", "index": "Technology", "group": "Tech & media", "gics": ["Information Technology"]},
    {"name": "Communication", "index": "Communication", "group": "Tech & media", "gics": ["Communication Services"]},
    {"name": "Financials", "index": "Financials", "group": "Financials", "gics": ["Financials"]},
    {"name": "Real Estate", "index": "Real Estate", "group": "Financials", "gics": ["Real Estate"]},
    {"name": "Health Care", "index": "Health Care", "group": "Healthcare", "gics": ["Health Care"]},
    {"name": "Consumer Disc.", "index": "Consumer Disc.", "group": "Consumption", "gics": ["Consumer Discretionary"]},
    {"name": "Consumer Staples", "index": "Consumer Staples", "group": "Consumption", "gics": ["Consumer Staples"]},
    {"name": "Energy", "index": "Energy", "group": "Commodities & energy", "gics": ["Energy"]},
    {"name": "Materials", "index": "Materials", "group": "Commodities & energy", "gics": ["Materials"]},
    {"name": "Industrials", "index": "Industrials", "group": "Industrials & cyclical", "gics": ["Industrials"]},
    {"name": "Utilities", "index": "Utilities", "group": "Industrials & cyclical", "gics": ["Utilities"]},
]
GROUPS = ["Tech & media", "Financials", "Healthcare", "Consumption", "Commodities & energy", "Industrials & cyclical"]

# Sector ETFs for Yahoo live index proxies
YAHOO = {
    "S&P 500": "^GSPC",
    "Technology": "XLK",
    "Communication": "XLC",
    "Financials": "XLF",
    "Real Estate": "XLRE",
    "Health Care": "XLV",
    "Consumer Disc.": "XLY",
    "Consumer Staples": "XLP",
    "Energy": "XLE",
    "Materials": "XLB",
    "Industrials": "XLI",
    "Utilities": "XLU",
}

PROF = None
M = None
CLS = None
HIST = None
U = {"list": {}, "cls": {}, "hist": {}, "progress": ""}


def bind(prof, clock):
    global PROF, M, CLS, HIST
    PROF = prof
    M = clock
    CLS = M.DATA / "classification.json"
    HIST = M.DATA / "history"
    HIST.mkdir(exist_ok=True)


def load_extras():
    p = M.DATA / "extras.json"
    try:
        raw = json.loads(p.read_text())
    except Exception:
        return {}
    return {k.upper(): v for k, v in raw.items() if not str(k).startswith("_") and isinstance(v, dict)}


def tape_symbols():
    """S&P 500 only — Smart Money / full-map refresh (not watchlist extras)."""
    return [s for s, c in U["list"].items() if not c.get("extra")]


def register_symbol(sym, meta=None):
    """Ad-hoc US ticker (search hit): quotes + stock view, not Smart Money tape."""
    sym = sym.upper()
    meta = dict(meta or {})
    meta.setdefault("extra", True)
    U["list"][sym] = {**U["list"].get(sym, {}), **meta}
    base = U["cls"].get(sym, {})
    U["cls"][sym] = {**base, **meta, "name": meta.get("name") or base.get("name") or sym}


def load_watchlist():
    p = M.DATA / "watchlist.json"
    try:
        raw = json.loads(p.read_text())
    except Exception:
        return {}
    return {k.upper(): v for k, v in raw.items() if not str(k).startswith("_") and isinstance(v, dict)}


def apply_extras(log=print):
    """US-listed names outside the S&P 500 (search + charts; not on the Smart Money tape)."""
    merged = {}
    merged.update(load_watchlist())
    merged.update(load_extras())
    if not merged:
        return
    for sym, meta in merged.items():
        register_symbol(sym, meta)
    log(f"US watchlist/extras: {len(merged)} symbols (e.g. {', '.join(list(merged)[:5])})")


def sp500():
    from sm import market as M_in

    get = (M or M_in).get
    urls = (
        "https://datahub.io/core/s-and-p-500-companies/r/constituents.csv",
        "https://raw.githubusercontent.com/datasets/s-and-p-500-companies/master/data/constituents.csv",
    )
    text = None
    for url in urls:
        try:
            text = get(url).decode()
            break
        except Exception:
            continue
    if not text:
        raise RuntimeError("could not download S&P 500 constituents")
    out = {}
    for row in csv.DictReader(io.StringIO(text)):
        sym = row["Symbol"].strip().replace(".", "-")
        gics = row["GICS Sector"].strip()
        sec = GICS_TO_NAME.get(gics, gics)
        out[sym] = {"name": row["Security"].strip(), "industry": (row.get("GICS Sub-Industry") or "").strip(), "sector": sec}
    return out


def _f(x):
    try:
        return float(str(x).strip())
    except (TypeError, ValueError):
        return None


def quote_yahoo(sym):
    y = yahoo_symbol(PROF, sym)
    raw = M.get_json(f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(y)}?interval=1d&range=5d", 15)
    res = (raw.get("chart") or {}).get("result") or []
    if not res:
        raise ValueError(f"no quote chart for {y}")
    d = res[0]
    meta = d["meta"]
    return {"pe": _f(meta.get("trailingPE")), "mcap": _f(meta.get("marketCap")), "high52": _f(meta.get("fiftyTwoWeekHigh")),
            "low52": _f(meta.get("fiftyTwoWeekLow")), "name": meta.get("shortName") or meta.get("symbol"),
            "ltp": meta.get("regularMarketPrice"), "pct": None, "fetched": time.time()}


def _read_json(path, default):
    try:
        if path.exists() and path.stat().st_size > 0:
            return json.loads(path.read_text())
    except Exception:
        pass
    return default


def build_classification(log=print):
    cls = _read_json(CLS, {})
    todo = [s for s in U["list"] if s not in cls or time.time() - cls[s].get("fetched", 0) > 7 * 86400]
    base = {s: U["list"][s] for s in U["list"]}
    for s, c in base.items():
        if s not in cls:
            cls[s] = {"macro": "US", "sector": c.get("sector"), "industry": c.get("industry"),
                      "basic": c.get("industry"), "name": c.get("name"), "fetched": 0}
    for i, s in enumerate(todo):
        try:
            q = quote_yahoo(s)
            cls[s] = {**cls.get(s, {}), **q, "sector": cls[s].get("sector"), "industry": cls[s].get("industry"),
                      "basic": cls[s].get("basic"), "name": cls[s].get("name") or q.get("name")}
        except Exception:
            time.sleep(0.5)
            continue
        if i % 25 == 0:
            U["progress"] = f"classifying stocks {len(cls)}/{len(U['list'])}"
            CLS.write_text(json.dumps(cls))
            U["cls"] = dict(cls)
        time.sleep(0.12)
    CLS.write_text(json.dumps(cls))
    U["cls"] = cls
    log(f"classification: {len(cls)} stocks")


def yahoo_daily(y):
    raw = M.get_json(f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(y)}?interval=1d&range=1y")
    res = (raw.get("chart") or {}).get("result") or []
    if not res:
        raise ValueError(f"no daily chart for {y}")
    d = res[0]
    o = d["indicators"]["quote"][0]
    return pd.DataFrame({"close": o["close"], "high": o["high"], "volume": o["volume"]},
                        index=pd.to_datetime(d["timestamp"], unit="s", utc=True).tz_convert(M.TZ).normalize().tz_localize(None)).dropna(subset=["close"])


def build_history(log=print):
    day = M.now().date().isoformat()
    p = HIST / f"{day}.pkl"
    if p.exists():
        U["hist"] = pd.read_pickle(p)
        return
    old = sorted(HIST.glob("*.pkl"))
    hist = pd.read_pickle(old[-1]) if old else {}
    U["hist"] = hist
    for i, s in enumerate(U["list"]):
        try:
            hist[s] = yahoo_daily(yahoo_symbol(PROF, s))
        except Exception:
            pass
        if i % 25 == 0:
            U["progress"] = f"loading price history {i}/{len(U['list'])}"
        time.sleep(0.15)
    for name, y in YAHOO.items():
        try:
            hist["IDX:" + name] = yahoo_daily(y)
        except Exception:
            pass
    pd.to_pickle(hist, p)
    for q in old:
        q.unlink(missing_ok=True)
    U["hist"] = hist
    U["progress"] = ""
    log(f"history: {len(hist)} series")


def members(sec, index_members=()):
    gics = set(sec.get("gics") or [])
    out = [s for s in index_members if s in U["list"]]
    for s in U["list"]:
        c = {**U["list"].get(s, {}), **U["cls"].get(s, {})}
        sec_name = c.get("sector")
        raw = None
        for g, n in GICS_TO_NAME.items():
            if n == sec_name:
                raw = g
                break
        if raw in gics or sec_name == sec["name"]:
            if s not in out:
                out.append(s)
    return out


def stats(sym):
    h = U["hist"].get(sym)
    if h is None or len(h) < 30:
        return {}
    c = h["close"]
    r = lambda n: float(c.iloc[-1] / c.iloc[-1 - n] - 1) * 100 if len(c) > n else None
    return {"w1": r(5), "m1": r(21), "m3": r(63), "dma50": float(c.iloc[-50:].mean()), "vol60": float(h["volume"].iloc[-60:].mean() or 0),
            "high52": float(h["high"].iloc[-250:].max()), "last_close": float(c.iloc[-1])}


def sector_series(syms, days=70):
    cols = [U["hist"][s]["close"].iloc[-days:] for s in syms if s in U["hist"] and len(U["hist"][s]) > days]
    if not cols:
        return None
    df = pd.concat(cols, axis=1).ffill().dropna()
    return (df / df.iloc[0] * 100).median(axis=1)