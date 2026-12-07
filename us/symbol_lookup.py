"""Resolve US tickers via Yahoo Finance search (outside S&P / extras lists)."""
import json
import re
import urllib.parse

from sm import market as M

_US_EXCH = frozenset({"NMS", "NYQ", "NGM", "NAS", "NCM", "PCX", "ASE", "BTS", "PNK", "YHD"})
_TICKER = re.compile(r"^[A-Z][A-Z0-9.\-]{0,9}$")


def search(q: str, limit: int = 10) -> list[dict]:
    q = (q or "").strip()
    if len(q) < 1:
        return []
    url = (
        "https://query2.finance.yahoo.com/v1/finance/search?"
        + urllib.parse.urlencode({"q": q, "quotesCount": limit, "newsCount": 0, "listsCount": 0})
    )
    try:
        data = json.loads(M.get(url, 18))
    except Exception:
        return []
    out = []
    for row in data.get("quotes") or []:
        if row.get("quoteType") not in ("EQUITY",):
            continue
        sym = (row.get("symbol") or "").upper()
        if not sym or "-" in sym and sym.count("-") > 1:
            continue
        ex = (row.get("exchange") or "").upper()
        if ex and ex not in _US_EXCH and "NASDAQ" not in (row.get("exchDisp") or "").upper() and "NYSE" not in (row.get("exchDisp") or "").upper():
            continue
        out.append({
            "sym": sym,
            "name": row.get("longname") or row.get("shortname") or sym,
            "extra": True,
            "lookup": True,
        })
    return out


def looks_like_ticker(q: str) -> bool:
    return bool(_TICKER.match((q or "").strip().upper()))