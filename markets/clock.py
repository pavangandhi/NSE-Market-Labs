"""Trading clock and HTTP helpers for a single market timezone."""
import json
import time
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from sm import market as _http


class Clock:
    def __init__(self, tz: str, data_dir: Path, *, open_hm=(9, 15), close_hm=(15, 30), holiday_url=None, extended=None):
        self.TZ = ZoneInfo(tz)
        self.DATA = data_dir
        self.DATA.mkdir(parents=True, exist_ok=True)
        self._open = open_hm[0] * 60 + open_hm[1]
        self._close = close_hm[0] * 60 + close_hm[1]
        self._holiday_url = holiday_url
        self.HOLI = self.DATA / "holidays.json"
        ext = extended or {}
        if ext:
            o = ext.get("open", open_hm)
            c = ext.get("close", close_hm)
            self._ext_open = o[0] * 60 + o[1]
            self._ext_close = c[0] * 60 + c[1]
            self._ext_overnight = bool(ext.get("overnight"))
        else:
            self._ext_open = self._ext_close = None
            self._ext_overnight = False

    @property
    def IST(self):
        return self.TZ

    @property
    def session_span(self):
        if self._ext_open is not None:
            if self._ext_overnight and self._ext_close <= self._ext_open:
                return 24 * 60 - self._ext_open + self._ext_close
            return max(self._close - self._open, self._ext_close - self._ext_open)
        return self._close - self._open

    def _in_band(self, m, start, end, overnight):
        if overnight and end <= start:
            return m >= start or m < end
        return start <= m <= end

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
        m = t.hour * 60 + t.minute
        d = t.date()
        if self._ext_open is not None:
            prev_day = d - timedelta(days=1)
            trading = self.is_trading_day(d) or (self._ext_overnight and m < self._ext_close and self.is_trading_day(prev_day))
            if not trading:
                return "closed"
            if self._ext_overnight and m < self._ext_close:
                return "after-hours"
            if m < self._ext_open:
                return "closed"
            if m < self._open:
                return "pre-market"
            if m <= self._close:
                return "open"
            return "after-hours"
        if not self.is_trading_day(d):
            return "closed"
        if m < self._open:
            return "pre-open" if m >= self._open - 15 else "closed"
        return "open" if m <= self._close else "closed"

    def is_open(self):
        return self.market_status() in ("open", "pre-market", "after-hours", "pre-open")

    def session_minutes(self, idx):
        lt = idx.tz_convert(self.TZ)
        return (lt.hour - self._open // 60) * 60 + lt.minute - (self._open % 60), pd.Index(lt.date)

    def minute_now(self):
        t = self.now()
        m = t.hour * 60 + t.minute
        if self._ext_open is not None and self._in_band(m, self._ext_open, self._ext_close, self._ext_overnight):
            if self._ext_overnight and m < self._ext_close:
                return (24 * 60 - self._ext_open) + m
            return max(0, m - self._ext_open)
        if not self.is_trading_day(t.date()):
            return -1
        if m < self._open or m >= self._close:
            return -1
        return m - self._open