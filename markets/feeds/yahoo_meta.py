"""Yahoo Finance chart/spark helpers: extended-hours prices and URLs."""

import urllib.parse


def chart_query(interval: str, range_: str, *, include_prepost: bool = True) -> str:
    q = urllib.parse.urlencode({"interval": interval, "range": range_})
    if include_prepost:
        q += "&includePrePost=true"
    return q


def spark_query(symbols: list[str], *, include_prepost: bool = True) -> str:
    sym = ",".join(urllib.parse.quote(s) for s in symbols)
    base = f"https://query2.finance.yahoo.com/v7/finance/spark?symbols={sym}&range=1d&interval=1m"
    return base + ("&includePrePost=true" if include_prepost else "")


def _pick(*vals):
    for v in vals:
        if v is None or v == "":
            continue
        try:
            return float(v)
        except (TypeError, ValueError):
            continue
    return None


def ltp_from_meta(meta: dict):
    """Last price for display: pre / regular / post / current (delayed ok)."""
    if not meta:
        return None
    state = (meta.get("marketState") or "").upper()
    pre = _pick(meta.get("preMarketPrice"))
    post = _pick(meta.get("postMarketPrice"))
    reg = _pick(meta.get("regularMarketPrice"))
    cur = _pick(meta.get("currentPrice"))

    if state in ("PRE", "PREPRE"):
        return pre or cur or reg
    if state in ("POST", "POSTPOST"):
        return post or cur or reg
    if state == "REGULAR":
        return reg or cur
    if pre is not None and reg is not None and abs(pre - reg) > 1e-6:
        return pre
    if post is not None and reg is not None and abs(post - reg) > 1e-6:
        return post
    return cur or reg or post or pre


def ltp_from_spark(meta: dict, closes):
    """Prefer last 1m close from spark (updates in pre/post); meta alone is often stale regular close."""
    if closes is not None:
        try:
            if len(closes):
                return float(closes.iloc[-1])
        except TypeError:
            pass
    return ltp_from_meta(meta)


def time_from_meta(meta: dict):
    if not meta:
        return None
    state = (meta.get("marketState") or "").upper()
    if state in ("PRE", "PREPRE"):
        return meta.get("preMarketTime") or meta.get("regularMarketTime")
    if state in ("POST", "POSTPOST"):
        return meta.get("postMarketTime") or meta.get("regularMarketTime")
    return meta.get("regularMarketTime") or meta.get("currentTradingPeriod", {}).get("regular", {}).get("end")