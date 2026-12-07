"""Alpaca Market Data API v2 (live US quotes). Paper keys work; data host is data.alpaca.markets."""
import json
import urllib.error
import urllib.parse
import urllib.request
from datetime import timedelta, timezone

import pandas as pd

from .yahoo_us import YahooUsProvider

_DEFAULT_DATA = "https://data.alpaca.markets"
_CHUNK = 100


def _len_closes(cl) -> int:
    if cl is None:
        return 0
    try:
        return len(cl)
    except TypeError:
        return 0


def alpaca_ticker(yahoo_sym: str) -> str | None:
    if not yahoo_sym or yahoo_sym.startswith("^"):
        return None
    return yahoo_sym.replace("-", ".")


class AlpacaUsProvider:
    name = "alpaca"

    def __init__(self, prof, clock, *, key_id: str, secret_key: str, data_base: str, feed: str = "iex",
                 paper_base: str | None = None):
        if not key_id or not secret_key:
            raise RuntimeError("Alpaca feed needs APCA_API_KEY_ID and APCA_API_SECRET_KEY (paper or live keys)")
        self.prof = prof
        self.clock = clock
        self.data_base = (data_base or _DEFAULT_DATA).rstrip("/")
        self.paper_base = (paper_base or "https://paper-api.alpaca.markets").rstrip("/")
        self.feed = (feed or "iex").strip().lower()
        self._headers = {"APCA-API-KEY-ID": key_id, "APCA-API-SECRET-KEY": secret_key, "Accept": "application/json"}
        self._yahoo = YahooUsProvider(prof, clock)

    def _get_json(self, url: str, timeout: int = 20):
        req = urllib.request.Request(url, headers=self._headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            body = e.read().decode(errors="replace")[:400]
            raise RuntimeError(f"Alpaca HTTP {e.code}: {body}") from e

    def verify_paper_account(self) -> str | None:
        """Optional sanity check: trading API on paper-api (not used for quotes)."""
        try:
            acc = self._get_json(f"{self.paper_base}/v2/account", 12)
            return acc.get("status") or acc.get("account_number")
        except Exception:
            return None

    def _session_start_utc(self) -> str:
        t = self.clock.now()
        ext = self.prof.get("session_extended") or {}
        o = ext.get("open") or self.prof["session"][0]
        start = t.replace(hour=o[0], minute=o[1], second=0, microsecond=0)
        if t < start:
            start -= timedelta(days=1)
        return start.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    @staticmethod
    def _ltp_from_snap(snap: dict):
        if not snap:
            return None, None, None
        trade = snap.get("latestTrade") or {}
        if trade.get("p") is not None:
            ltp, ts = float(trade["p"]), trade.get("t")
        else:
            mb = snap.get("minuteBar") or {}
            ltp = mb.get("c")
            ts = mb.get("t")
        if ltp is None:
            q = snap.get("latestQuote") or {}
            ap, bp = q.get("ap"), q.get("bp")
            if ap is not None and bp is not None:
                ltp = (float(ap) + float(bp)) / 2
                ts = q.get("t")
            elif ap is not None:
                ltp, ts = float(ap), q.get("t")
            elif bp is not None:
                ltp, ts = float(bp), q.get("t")
        prev = (snap.get("prevDailyBar") or {}).get("c")
        if prev is not None:
            prev = float(prev)
        t_unix = None
        if ts:
            try:
                t_unix = int(pd.Timestamp(ts).timestamp())
            except Exception:
                pass
        return (float(ltp) if ltp is not None else None), prev, t_unix

    def _bars_closes(self, tickers: list[str]) -> dict[str, pd.Series]:
        if not tickers:
            return {}
        start = self._session_start_utc()
        q = urllib.parse.urlencode({
            "symbols": ",".join(tickers),
            "timeframe": "1Min",
            "start": start,
            "limit": 10000,
            "feed": self.feed,
        })
        data = self._get_json(f"{self.data_base}/v2/stocks/bars?{q}", 25)
        out = {}
        for sym, bars in (data.get("bars") or {}).items():
            if not bars:
                continue
            idx = pd.to_datetime([b["t"] for b in bars], utc=True)
            out[sym] = pd.Series([float(b["c"]) for b in bars], index=idx)
        return out

    def spark_batch(self, symbols):
        yahoo_syms = list(symbols)
        idx_syms = [y for y in yahoo_syms if y.startswith("^")]
        tradable = [(y, alpaca_ticker(y)) for y in yahoo_syms if alpaca_ticker(y)]
        ticker_to_yahoo = {t: y for y, t in tradable}
        tickers = list(ticker_to_yahoo.keys())
        out = {}

        for i in range(0, len(tickers), _CHUNK):
            chunk = tickers[i:i + _CHUNK]
            q = urllib.parse.urlencode({"symbols": ",".join(chunk), "feed": self.feed})
            try:
                data = self._get_json(f"{self.data_base}/v2/stocks/snapshots?{q}", 25)
            except Exception:
                data = {}
            snaps = data if isinstance(data, dict) else {}
            for t, snap in snaps.items():
                y = ticker_to_yahoo.get(t)
                if not y:
                    continue
                ltp, prev, t_unix = self._ltp_from_snap(snap)
                if ltp is None:
                    continue
                out[y] = {"ltp": ltp, "prev": prev, "time": t_unix, "market_state": None, "closes": None}

        try:
            bar_map = {}
            for i in range(0, len(tickers), _CHUNK):
                for t, s in self._bars_closes(tickers[i:i + _CHUNK]).items():
                    y = ticker_to_yahoo.get(t)
                    if y:
                        bar_map[y] = s
            for y, s in bar_map.items():
                if y in out:
                    out[y]["closes"] = s
                    if out[y]["ltp"] is None and len(s):
                        out[y]["ltp"] = float(s.iloc[-1])
        except Exception:
            pass

        missing = [y for y in yahoo_syms if y not in out or _len_closes(out[y].get("closes")) < 2]
        missing = list(dict.fromkeys(missing + idx_syms))
        if missing:
            try:
                yf = self._yahoo.spark_batch(missing)
                for y, g in yf.items():
                    if y in out:
                        if g.get("closes") is not None and len(g["closes"]) > 1:
                            out[y]["closes"] = g["closes"]
                        out[y].setdefault("prev", g.get("prev"))
                        if g.get("ltp") is not None:
                            out[y]["ltp"] = g["ltp"]
                    else:
                        out[y] = g
            except Exception:
                pass
        return out

    def chart_meta(self, y_sym, interval="1m", range_="1d", timeout=8):
        return self._yahoo.chart_meta(y_sym, interval, range_, timeout)