"""Google News headlines for US sectors and stocks."""
import re
import time
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

_CACHE = {}
RESULTS = re.compile(r"\b(q[1-4]|quarter|results?|profit|earnings|revenue|ebitda|net income|fy2\d)\b", re.I)
POLICY = re.compile(r"\b(fed|fomc|treasury|sec |congress|tariff|regulat|cpi|inflation|rate hike|rate cut|white house)\b", re.I)
QUERY = {
    "Technology": "technology stocks OR apple OR microsoft OR nvidia",
    "Communication": "communication stocks OR meta OR alphabet OR netflix",
    "Financials": "bank stocks OR jpmorgan OR goldman sachs",
    "Real Estate": "reit stocks OR real estate stocks",
    "Health Care": "healthcare stocks OR unitedhealth OR eli lilly",
    "Consumer Disc.": "consumer discretionary stocks OR amazon OR tesla",
    "Consumer Staples": "consumer staples stocks OR procter gamble OR costco",
    "Energy": "energy stocks OR exxon OR chevron",
    "Materials": "materials stocks OR freeport OR dow chemical",
    "Industrials": "industrials stocks OR boeing OR caterpillar",
    "Utilities": "utility stocks OR nextera OR duke energy",
}

M = None
PROF = None


def bind(prof, clock):
    global M, PROF
    PROF = prof
    M = clock


def tag(title):
    return "RESULTS" if RESULTS.search(title) else "POLICY" if POLICY.search(title) else "NEWS"


def search(q, days=30, limit=20):
    key = (q, days, PROF["id"])
    if key in _CACHE and time.time() - _CACHE[key][0] < 900:
        return _CACHE[key][1]
    hl, gl, ceid = PROF["news_gl"]
    url = "https://news.google.com/rss/search?q=" + urllib.parse.quote(f"{q} when:{days}d") + f"&hl={hl}&gl={gl}&ceid={ceid}"
    try:
        root = ET.fromstring(M.get(url))
    except Exception:
        return _CACHE.get(key, (0, []))[1]
    out, seen, cutoff = [], set(), datetime.now(timezone.utc) - timedelta(days=days)
    for it in root.iter("item"):
        src, title = it.findtext("source", ""), it.findtext("title", "")
        if src and title.endswith(" - " + src):
            title = title[: -len(src) - 3]
        k = title.lower()[:60]
        if k in seen:
            continue
        seen.add(k)
        try:
            t = parsedate_to_datetime(it.findtext("pubDate"))
        except Exception:
            continue
        if t < cutoff:
            continue
        out.append({"time": t.isoformat(), "title": title, "source": src, "link": it.findtext("link", ""), "tag": tag(title)})
    out.sort(key=lambda x: x["time"], reverse=True)
    _CACHE[key] = (time.time(), out[:limit])
    return out[:limit]


def sector(name, wait=True):
    q = QUERY.get(name, name + " stocks US")
    if not wait:
        return _CACHE.get((q, 30, PROF["id"]), (0, []))[1]
    return search(q)


def warm(names):
    for n in names:
        sector(n)
        time.sleep(0.5)
    market()


def stock(sym, company):
    short = re.sub(r"\b(inc\.?|corp\.?|corporation|company|co\.?|plc)\b", "", company or sym, flags=re.I).strip(" .,")
    return search(f'"{short}" OR {sym} stock', days=60, limit=12)


def market():
    return search("US stock market OR S&P 500", days=14, limit=16)