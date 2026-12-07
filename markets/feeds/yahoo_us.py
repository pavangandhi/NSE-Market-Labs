"""Yahoo Finance batch spark + chart (default US quotes)."""
import json
import urllib.parse

import pandas as pd

from markets.profiles import yahoo_symbol

SPARK = "https://query2.finance.yahoo.com/v7/finance/spark?symbols={}&range=1d&interval=1m"


class YahooUsProvider:
    name = "yahoo"

    def __init__(self, prof, clock):
        self.prof = prof
        self.clock = clock

    def _y(self, sym):
        return yahoo_symbol(self.prof, sym) if not sym.startswith("^") and ":=" not in sym else sym

    def spark_batch(self, symbols):
        if not symbols:
            return {}
        out = {}
        d = json.loads(self.clock.get(SPARK.format(",".join(urllib.parse.quote(s) for s in symbols))))
        for res in d.get("spark", {}).get("result") or []:
            r = (res.get("response") or [None])[0]
            if not r or not r.get("timestamp"):
                continue
            m = r["meta"]
            s = pd.Series(r["indicators"]["quote"][0]["close"], index=pd.to_datetime(r["timestamp"], unit="s", utc=True)).dropna()
            out[res["symbol"]] = {"closes": s, "ltp": m.get("regularMarketPrice"), "prev": m.get("chartPreviousClose"),
                                  "time": m.get("regularMarketTime"), "market_state": m.get("marketState")}
        return out

    def chart_meta(self, y_sym, interval="1m", range_="1d", timeout=8):
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(y_sym)}?interval={interval}&range={range_}"
        return self.clock.get_json(url, timeout)["chart"]["result"][0]