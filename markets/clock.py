"""Trading clock and HTTP helpers for a single market timezone."""
import json
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from sm import market as _http


class Clock:
    def __init__(self, tz: str, data_dir: Path, *, open_hm=(9, 15), close_hm=(15, 30), holiday_url=None):
        self.TZ = ZoneInfo(tz)
        self.DATA = data_dir
        self.DATA.mkdir(parents=True, exist_ok=True)
        self._open = open_hm[0] * 60 + open_hm[1]
        self._close = close_hm[0] * 60 + close_hm[1]
        self._holiday_url = holiday_url
        self.HOLI = self.DATA / "holidays.json"

    @property
    def IST(self):
        return self.TZ

    @property
    def session_span(self):
        return self._close - self._open

    def get(self, url, timeout=35):
        return _http.get(url, timeout)

    def get_json(self, url, timeout=35):
        return _http.get_json(url, timeout)

    def holidays(self):
        try:
            d = json.loads(self.HOLI.read_text())
            if time.time() - d["fetched"] < 7 * 86400:
                return set(d["days"])
        except Exception:
            d = None
        if not self._holiday_url:
            return set(d["days"]) if d else set()
        try:
            rows = self.get_json(self._holiday_url, 15).get("CM", [])
            days = sorted({datetime.strptime(r["tradingDate"], "%d-%b-%Y").date().isoformat() for r in rows})
            self.HOLI.write_text(json.dumps({"days": days, "fetched": time.time()}))
            return set(days)
        except Exception:
            return set(d["days"]) if d else set()

    def now(self):
        return datetime.now(self.TZ)

    def is_trading_day(self, d, hol=None):
        return d.weekday() < 5 and d.isoformat() not in (hol if hol is not None else self.holidays())

    def market_status(self, t=None):
        t = t or self.now()
        if not self.is_trading_day(t.date()):
            return "closed"
        m = t.hour * 60 + t.minute
        if m < self._open:
            return "pre-open" if m >= self._open - 15 else "closed"
        return "open" if m < self._close else "closed"

    def is_open(self):
        return self.market_status() == "open"

    def session_minutes(self, idx):
        lt = idx.tz_convert(self.TZ)
        return (lt.hour - self._open // 60) * 60 + lt.minute - (self._open % 60), pd.Index(lt.date)

    def minute_now(self):
        t = self.now()
        if not self.is_trading_day(t.date()):
            return -1
        m = t.hour * 60 + t.minute
        if m < self._open or m >= self._close:
            return -1
        return m - self._open