"""Yahoo Finance batch spark + chart (default US quotes, incl. pre/post when available)."""
import json
import urllib.parse

import pandas as pd

from markets.profiles import yahoo_symbol
from .yahoo_meta import chart_query, ltp_from_meta, ltp_from_spark, spark_query, time_from_meta

CHART = "https://query1.finance.yahoo.com/v8/finance/chart/{}"


class YahooUsProvider:
    name = "yahoo"

    def __init__(self, prof, clock):
        self.prof = prof
        self.clock = clock
        self._prepost = prof.get("yahoo_prepost", True)

    def _y(self, sym):
        return yahoo_symbol(self.prof, sym) if not sym.startswith("^") and ":=" not in sym else sym

    def spark_batch(self, symbols):
        if not symbols:
            return {}
        out = {}
        url = spark_query(symbols, include_prepost=self._prepost)
        d = json.loads(self.clock.get(url, 20))
        for res in d.get("spark", {}).get("result") or []:
            r = (res.get("response") or [None])[0]
            if not r or not r.get("timestamp"):
                continue
            m = r["meta"]
            s = pd.Series(r["indicators"]["quote"][0]["close"], index=pd.to_datetime(r["timestamp"], unit="s", utc=True)).dropna()
            ltp = ltp_from_spark(m, s)
            out[res["symbol"]] = {"closes": s, "ltp": ltp, "prev": m.get("chartPreviousClose") or m.get("previousClose"),
                                  "time": time_from_meta(m) or m.get("regularMarketTime"),
                                  "market_state": m.get("marketState")}
        return out

    def chart_meta(self, y_sym, interval="1m", range_="1d", timeout=8):
        q = chart_query(interval, range_, include_prepost=self._prepost)
        url = CHART.format(urllib.parse.quote(y_sym, safe="")) + "?" + q
        return self.clock.get_json(url, timeout)["chart"]["result"][0]