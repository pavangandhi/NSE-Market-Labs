"""TradingView UDF-compatible quote server (Charting Library datafeed backend).

Point ML_TV_UDF_URL at your server implementing https://www.tradingview.com/charting-library-docs/latest/connecting_data/UDF/
at minimum: GET /config and GET /quotes?symbols=EXCHANGE:SYMBOL,...
"""
import json
import urllib.parse

import pandas as pd

from markets.profiles import yahoo_symbol
from .yahoo_us import YahooUsProvider


class TvUdfProvider:
    name = "tv_udf"

    def __init__(self, prof, clock, base_url: str, symbol_map: dict | None = None):
        self.prof = prof
        self.clock = clock
        self.base = base_url.rstrip("/")
        self.symbol_map = symbol_map or {}
        self._yahoo = YahooUsProvider(prof, clock)

    def tv_symbol(self, yahoo_sym: str) -> str:
        if yahoo_sym in self.symbol_map:
            return self.symbol_map[yahoo_sym]
        if yahoo_sym.startswith("^"):
            return self.symbol_map.get(yahoo_sym, yahoo_sym)
        bare = yahoo_sym.replace("-", ".")
        tpl = self.symbol_map.get("default", "NASDAQ:{sym}")
        return tpl.format(sym=bare)

    def yahoo_to_tv_batch(self, yahoo_syms: list[str]) -> dict[str, str]:
        return {y: self.tv_symbol(y) for y in yahoo_syms}

    def quotes(self, tv_syms: list[str]) -> dict:
        if not tv_syms:
            return {}
        q = ",".join(urllib.parse.quote(s, safe=":") for s in tv_syms)
        for path in (f"/quotes?symbols={q}", f"/quote?symbols={q}"):
            try:
                raw = self.clock.get(self.base + path, 12)
                data = json.loads(raw)
                if data.get("s") == "ok" and data.get("d"):
                    return {row["n"]: row.get("v") or {} for row in data["d"] if row.get("s") == "ok"}
            except Exception:
                continue
        return {}

    def spark_batch(self, symbols):
        y2t = self.yahoo_to_tv_batch(symbols)
        tv_list = list(dict.fromkeys(y2t.values()))
        got = self.quotes(tv_list)
        out = {}
        rev = {v: k for k, v in y2t.items()}
        for tv, v in got.items():
            y = rev.get(tv)
            if not y or not v:
                continue
            ltp = v.get("lp")
            prev = v.get("prev_close_price") or v.get("prev_close")
            if ltp is None:
                continue
            out[y] = {
                "ltp": ltp,
                "prev": prev,
                "time": v.get("rtc") or v.get("time"),
                "market_state": v.get("market_state") or v.get("status"),
                "closes": None,
            }
        missing = [s for s in symbols if s not in out]
        for y in list(out):
            cl = out[y].get("closes")
            if cl is None or (hasattr(cl, "__len__") and len(cl) <= 1):
                missing.append(y)
        missing = list(dict.fromkeys(missing))
        if missing:
            try:
                yf = self._yahoo.spark_batch(missing)
                for y, g in yf.items():
                    if y in out and g.get("closes") is not None:
                        out[y]["closes"] = g["closes"]
                        out[y].setdefault("prev", g.get("prev"))
                    else:
                        out[y] = g
            except Exception:
                pass
        return out

    def chart_meta(self, y_sym, interval="1m", range_="1d", timeout=8):
        return self._yahoo.chart_meta(y_sym, interval, range_, timeout)