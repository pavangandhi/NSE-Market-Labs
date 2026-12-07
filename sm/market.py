"""NSE clock in IST (hours, holidays) and HTTP helpers (retries; cache when NSE is slow)."""
import json
import ssl
import time
import urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

IST = ZoneInfo("Asia/Kolkata")
DATA = Path(__file__).resolve().parent.parent / "data"
DATA.mkdir(exist_ok=True)
HOLI = DATA / "holidays.json"
CACHE = DATA / "nse_cache"
CACHE.mkdir(exist_ok=True)

_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
_NSE_HEADERS = {"User-Agent": _UA, "Accept": "application/json,text/plain,*/*", "Accept-Language": "en-IN,en;q=0.9",
                "Referer": "https://www.nseindia.com/"}
_GENERIC_HEADERS = {"User-Agent": _UA, "Accept": "*/*"}
_SSL = ssl.create_default_context()


def _is_nse(url):
    return "nseindia.com" in url


def _open(req, timeout, retries=4):
    last = None
    for attempt in range(retries):
        try:
            return urllib.request.urlopen(req, timeout=timeout, context=_SSL)
        except Exception as e:
            last = e
            if attempt < retries - 1:
                time.sleep(min(2 ** attempt, 12))
    raise last


def get(url, timeout=45):
    headers = dict(_NSE_HEADERS if _is_nse(url) else _GENERIC_HEADERS)
    req = urllib.request.Request(url, headers=headers)
    with _open(req, timeout) as r:
        return r.read()


def get_json(url, timeout=45):
    return json.loads(get(url, timeout))


def get_json_cached(url, name, max_age=600):
    """Live NSE fetch; on failure return last good JSON (up to 24h stale)."""
    path = CACHE / f"{name}.json"
    try:
        body = get_json(url, timeout=45)
        path.write_text(json.dumps({"fetched": time.time(), "body": body}))
        return body
    except Exception:
        if path.exists():
            wrap = json.loads(path.read_text())
            if time.time() - wrap.get("fetched", 0) < 86400:
                return wrap["body"]
        raise


def holidays():
    """NSE trading holidays from NSE's public list, refreshed once a week."""
    try:
        d = json.loads(HOLI.read_text())
        if time.time() - d["fetched"] < 7 * 86400:
            return set(d["days"])
    except Exception:
        d = None
    try:
        rows = get_json_cached("https://www.nseindia.com/api/holiday-master?type=trading", "holidays").get("CM", [])
        days = sorted({datetime.strptime(r["tradingDate"], "%d-%b-%Y").date().isoformat() for r in rows})
        HOLI.write_text(json.dumps({"days": days, "fetched": time.time()}))
        return set(days)
    except Exception:
        return set(d["days"]) if d else set()


def now_ist():
    return datetime.now(IST)


def now():
    """Session clock (alias for US Clock compatibility in shared app helpers)."""
    return now_ist()


def is_trading_day(d, hol=None):
    return d.weekday() < 5 and d.isoformat() not in (hol if hol is not None else holidays())


def market_status(t=None):
    t = t or now_ist()
    m = t.hour * 60 + t.minute
    if not is_trading_day(t.date()):
        return "closed"
    if m < 555:
        return "pre-open" if m >= 540 else "closed"
    return "open" if m <= 930 else "closed"


def is_open():
    return market_status() == "open"


def session_minutes(idx):
    """Minutes since 09:15 IST for a UTC index, and each bar's IST date."""
    lt = idx.tz_convert(IST)
    return (lt.hour - 9) * 60 + lt.minute - 15, pd.Index(lt.date)


def minute_now():
    t = now_ist()
    return t.hour * 60 + t.minute - 555