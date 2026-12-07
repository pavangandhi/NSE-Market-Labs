"""Plain-language research note for US stocks (Yahoo fundamentals + Wikipedia + price trend)."""
import json
import re
import time
import urllib.parse

import numpy as np
import pandas as pd

from markets.profiles import PROFILES, yahoo_symbol
from sm import market as M
from lab.market_env import apply
from lab import bars as B
from lab import swing as S

ROOT = PROFILES["us"]["data_dir"]
DIR = ROOT / "research"
DIR.mkdir(parents=True, exist_ok=True)


def _f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def _load_cls():
    p = ROOT / "classification.json"
    try:
        return json.loads(p.read_text())
    except Exception:
        return {}


def wiki(name):
    if not name:
        return None
    short = re.sub(r"\b(inc\.?|corp\.?|corporation|company|ltd\.?)$", "", name.strip(), flags=re.I).strip()
    try:
        s = M.get_json(
            "https://en.wikipedia.org/w/api.php?action=query&list=search&format=json&srlimit=3&srsearch="
            + urllib.parse.quote(f"{short} company United States"),
            15,
        )
        for hit in s.get("query", {}).get("search", []):
            title = hit["title"]
            words = [w for w in re.findall(r"[a-z]+", short.lower()) if len(w) > 2][:3]
            if words and not any(w in title.lower() for w in words):
                continue
            p = M.get_json(
                "https://en.wikipedia.org/api/rest_v1/page/summary/" + urllib.parse.quote(title.replace(" ", "_")),
                15,
            )
            ext = p.get("extract") or ""
            if ext:
                sent = re.split(r"(?<=[.!?])\s+", ext)
                return {"text": " ".join(sent[:3]), "url": (p.get("content_urls") or {}).get("desktop", {}).get("page"), "title": title}
    except Exception:
        return None
    return None


def yahoo_quote(sym):
    y = yahoo_symbol(PROFILES["us"], sym)
    d = M.get_json(f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(y)}?interval=1d&range=5d", 20)["chart"]["result"][0]
    return d.get("meta") or {}


def yahoo_modules(sym):
    y = yahoo_symbol(PROFILES["us"], sym)
    mods = "incomeStatementHistoryQuarterly,financialData,summaryProfile,defaultKeyStatistics,price"
    for host in ("query1.finance.yahoo.com", "query2.finance.yahoo.com"):
        try:
            url = f"https://{host}/v10/finance/quoteSummary/{urllib.parse.quote(y)}?modules={mods}"
            d = M.get_json(url, 20)
            res = (d.get("quoteSummary") or {}).get("result") or []
            if res:
                return res[0]
        except Exception:
            continue
    return {}


def quarters_from_yahoo(mod):
    hist = ((mod.get("incomeStatementHistoryQuarterly") or {}).get("incomeStatementHistory")) or []
    out = []
    for row in hist[-8:]:
        raw = row.get("endDate") or {}
        if isinstance(raw, dict):
            ts = raw.get("raw")
            if ts:
                d = pd.Timestamp(ts, unit="s")
            else:
                continue
        else:
            try:
                d = pd.Timestamp(raw)
            except Exception:
                continue
        inc = _f((row.get("totalRevenue") or {}).get("raw"))
        pat = _f((row.get("netIncome") or {}).get("raw"))
        out.append(
            {
                "date": str(d.date()),
                "label": d.strftime("%b %y"),
                "income": inc / 1e6 if inc is not None else None,
                "profit": pat / 1e6 if pat is not None else None,
            }
        )
    return sorted(out, key=lambda x: x["date"])


def ret(sym, days):
    d = B.load(sym, "1d")
    if d is None or len(d) <= days:
        return None
    c = d.close.values
    return round(float((c[-1] / c[-1 - days] - 1) * 100), 1)


def sector_strength(sym, cls):
    me = cls.get(sym) or {}
    mates = [k for k, v in cls.items() if v.get("sector") == me.get("sector")]
    r = [x for x in (ret(k, 63) for k in mates[:60]) if x is not None]
    sp = ret("SPX", 63)
    return {
        "sector": me.get("sector"),
        "sector_3m": round(float(np.median(r)), 1) if r else None,
        "nifty_3m": sp,
        "rel": round(float(np.median(r)) - sp, 1) if r and sp is not None else None,
        "n": len(r),
    }


def peers(sym, cls):
    me = cls.get(sym) or {}
    same = [(k, v) for k, v in cls.items() if v.get("sector") == me.get("sector") and k != sym]
    same.sort(key=lambda kv: -(kv[1].get("mcap") or 0))
    return [
        {
            "sym": k,
            "name": (v.get("name") or k)[:28],
            "mcap_cr": round((v.get("mcap") or 0) / 1e9, 2),
            "pe": v.get("pe"),
        }
        for k, v in same[:6]
    ]


def clip(x, lo, hi):
    return max(lo, min(hi, x))


def lin(v, a, b):
    if v is None:
        return None
    return round(clip((v - a) / (b - a) * 10, 0, 10), 1)


def macro_reading():
    out = {}
    for fac, y in {"us": "^GSPC", "oil": "CL=F", "rates": "^TNX"}.items():
        try:
            d = M.get_json(f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(y)}?interval=1d&range=6mo", 15)["chart"]["result"][0]
            c = [x for x in d["indicators"]["quote"][0]["close"] if x]
            out[fac] = {"now": round(c[-1], 2), "chg3m": round((c[-1] / c[-64] - 1) * 100, 1) if len(c) > 64 else None}
        except Exception:
            pass
    return out


def build(sym):
    apply("us")
    cls = _load_cls()
    ym = yahoo_modules(sym)
    meta = yahoo_quote(sym)
    price = ym.get("price") or {}
    q = {**(cls.get(sym) or {})}
    q.setdefault("pe", _f(meta.get("trailingPE")))
    q.setdefault("mcap", _f(meta.get("marketCap")))
    q.setdefault("high52", _f(meta.get("fiftyTwoWeekHigh")))
    q.setdefault("low52", _f(meta.get("fiftyTwoWeekLow")))
    q.setdefault("ltp", meta.get("regularMarketPrice"))
    q.setdefault("name", meta.get("shortName") or meta.get("symbol"))
    if price.get("regularMarketPrice"):
        q["ltp"] = price["regularMarketPrice"].get("raw") if isinstance(price["regularMarketPrice"], dict) else price["regularMarketPrice"]
    fin = quarters_from_yahoo(ym)
    prof = (ym.get("summaryProfile") or {})
    fin_d = ym.get("financialData") or {}
    stats = ym.get("defaultKeyStatistics") or {}

    name = q.get("name") or prof.get("longName") or sym
    sector = q.get("sector") or prof.get("sector")
    industry = q.get("industry") or prof.get("industry")
    what = (prof.get("longBusinessSummary") or prof.get("industryDisp") or industry or sector or "US listed company")[:480]
    wk = wiki(name)

    mcap = _f(q.get("mcap")) or _f((stats.get("marketCap") or {}).get("raw"))
    mcap_b = mcap / 1e9 if mcap else None
    pe = _f(q.get("pe")) or _f((stats.get("trailingPE") or {}).get("raw"))
    spe = None
    sec = sector_strength(sym, cls)
    pr = peers(sym, cls)
    if pr:
        pes = [p["pe"] for p in pr if p.get("pe") and p["pe"] > 0]
        spe = float(np.median(pes)) if pes else None

    inc = [x["income"] for x in fin if x["income"] is not None]
    pat = [x["profit"] for x in fin if x["profit"] is not None]
    ttm_inc = sum(inc[-4:]) if len(inc) >= 4 else None
    ttm_pat = sum(pat[-4:]) if len(pat) >= 4 else None
    g_inc = g_pat = None
    if len(inc) >= 5 and inc[-1] and inc[-5]:
        g_inc = (inc[-1] / inc[-5] - 1) * 100
    if len(pat) >= 5 and pat[-1] is not None and pat[-5]:
        g_pat = (pat[-1] / pat[-5] - 1) * 100 if pat[-5] else None
    margin = ttm_pat / ttm_inc * 100 if ttm_inc and ttm_pat is not None else None
    profit_q = sum(1 for p in pat if p is not None and p > 0)

    tech = {"ret1y": ret(sym, 250), "ret3m": ret(sym, 63)}
    try:
        d = B.load(sym, "1d")
        if d is not None and len(d) > 260:
            f = S.features(d[d.volume > 0], S.nifty_table())
            i = f["n"] - 1
            tech.update(
                {
                    "uptrend": bool(f["uptrend"][i]),
                    "rs63": round(float(f["rs63"][i]), 1) if np.isfinite(f["rs63"][i]) else None,
                    "from_high": round(float((f["c"][i] / f["hh252"][i] - 1) * 100), 1) if np.isfinite(f["hh252"][i]) else None,
                    "atr_pct": round(float(f["atr"][i] / f["c"][i] * 100), 2),
                }
            )
    except Exception:
        pass

    de = _f((fin_d.get("debtToEquity") or {}).get("raw"))
    if de is not None:
        de = de / 100

    mac = macro_reading()
    econ = [
        {"factor": "us", "name": "US stock market", "effect": 1, "why": "Broad risk appetite and funding conditions.", "reading": mac.get("us"), "push": 1 if (mac.get("us") or {}).get("chg3m", 0) > 3 else -1 if (mac.get("us") or {}).get("chg3m", 0) < -3 else None},
        {"factor": "oil", "name": "Oil", "effect": -1, "why": "Energy and transport costs.", "reading": mac.get("oil"), "push": -1 if (mac.get("oil") or {}).get("chg3m", 0) > 5 else None},
        {"factor": "rates", "name": "Interest rates", "effect": -1, "why": "Discount rates and borrowing costs.", "reading": mac.get("rates"), "push": -1 if (mac.get("rates") or {}).get("chg3m", 0) > 5 else 1 if (mac.get("rates") or {}).get("chg3m", 0) < -5 else None},
    ]

    sc = {}
    sc["Business"] = lin(np.log10(max(mcap or 1, 1)), 8, 12)
    sc["Growth"] = round(np.nanmean([x for x in (lin(g_inc, -10, 25), lin(g_pat, -20, 40)) if x is not None]), 1) if g_inc is not None or g_pat is not None else None
    sc["Profitability"] = lin(margin, 0, 25) if margin is not None else None
    sc["Financial health"] = lin(2 - (de or 1), 0, 2) if de is not None else None
    sc["Valuation"] = 7 if pe and spe and pe < spe else 5 if pe and spe and pe < 1.2 * spe else 3 if pe else None
    sc["Industry & economy"] = lin(sec.get("rel"), -8, 8) if sec.get("rel") is not None else 5
    if tech:
        m = (4 if tech.get("uptrend") else 0) + (lin(tech.get("from_high"), -30, 0) or 0) * 0.3 + (3 if (tech.get("rs63") or 0) > 0 else 0)
        sc["Momentum"] = round(clip(m, 0, 10), 1)
    W = {"Business": 15, "Growth": 20, "Profitability": 15, "Financial health": 15, "Valuation": 15, "Industry & economy": 10, "Momentum": 10}
    have = {k: v for k, v in sc.items() if v is not None}
    total = round(sum(have[k] * W[k] for k in have) / sum(W[k] for k in have) * 10) if have else None
    grade = None if total is None else ("Strong" if total >= 75 else "Good" if total >= 62 else "Average" if total >= 48 else "Weak" if total >= 35 else "Poor")

    size_word = "large" if (mcap_b or 0) >= 200 else "mid-sized" if (mcap_b or 0) >= 10 else "small"
    lines = [
        f"{name}: {what[:200]}{'…' if len(what) > 200 else ''}",
        f"It is a {size_word} company: market value about ${mcap_b:,.1f} billion." if mcap_b else f"{name} ({sym}).",
    ]
    if ttm_inc is not None:
        lines.append(
            f"Last four reported quarters: revenue about ${ttm_inc:,.0f} million"
            + (f", net income ${ttm_pat:,.0f} million." if ttm_pat is not None else ".")
        )
    if pe and pe > 0:
        lines.append(f"Trailing P/E about {pe:.1f}×" + (f" (sector median ~{spe:.1f}×)." if spe else "."))

    swot = {
        "Strengths": [],
        "Weaknesses": [],
        "Opportunities": [],
        "Threats": [],
    }
    if g_pat is not None and g_pat > 15:
        swot["Strengths"].append(f"Earnings trend up about {g_pat:.0f}% vs a year ago (Yahoo quarterly).")
    if margin is not None and margin > 15:
        swot["Strengths"].append(f"Solid net margin (~{margin:.1f}% on revenue).")
    if g_pat is not None and g_pat < -10:
        swot["Weaknesses"].append(f"Earnings down about {abs(g_pat):.0f}% vs a year ago.")
    if de is not None and de > 1.5:
        swot["Weaknesses"].append(f"Debt/equity around {de:.1f}× (Yahoo financials).")
    if sec.get("rel") is not None and sec["rel"] > 2:
        swot["Opportunities"].append(f"Sector outperforming the S&P 500 over 3 months ({sec['rel']:+.1f} pts).")
    if (mac.get("us") or {}).get("chg3m", 0) < -5:
        swot["Threats"].append("US equities have been weak over the last 3 months.")

    for k in swot:
        if not swot[k]:
            swot[k] = ["Nothing stands out in the data."]

    return {
        "market": "us",
        "sym": sym,
        "name": name,
        "built": int(time.time()),
        "macro": "United States",
        "sector": sector,
        "industry": industry,
        "basic": industry or sector,
        "what": what,
        "summary": lines,
        "wiki": wk,
        "mcap_cr": round(mcap_b, 2) if mcap_b else None,
        "pe": round(pe, 1) if pe else None,
        "sector_pe": round(spe, 1) if spe else None,
        "high52": q.get("high52"),
        "low52": q.get("low52"),
        "ltp": q.get("ltp"),
        "results": fin,
        "ttm": {
            "income": ttm_inc,
            "profit": ttm_pat,
            "margin": round(margin, 1) if margin is not None else None,
            "g_inc": round(g_inc, 1) if g_inc is not None else None,
            "g_pat": round(g_pat, 1) if g_pat is not None else None,
            "q_yoy": None,
            "norm": 12,
            "pairs": min(4, len(fin) - 1),
            "profit_q": profit_q,
            "n_q": len(pat),
        },
        "balance": {"de": de, "as_of": "Yahoo financials"},
        "financial": sector in ("Financial Services", "Financials"),
        "peers": pr,
        "sector_strength": sec,
        "economy": econ,
        "tech": tech,
        "scores": sc,
        "weights": W,
        "total": total,
        "grade": grade,
        "swot": swot,
        "sources": ["Yahoo Finance", "Wikipedia", "Daily price history"],
        "delivery": None,
    }


def report(sym, fresh=False):
    sym = sym.upper()
    p = DIR / f"{sym}.json"
    if not fresh and p.exists() and time.time() - p.stat().st_mtime < 12 * 3600:
        return json.loads(p.read_text())
    try:
        r = build(sym)
    except Exception as e:
        return {"error": str(e), "sym": sym, "market": "us"}
    p.write_text(json.dumps(r, default=float))
    return r