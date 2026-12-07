"""Session label shown in the UI: local exchange clock + Yahoo marketState when available."""

_YAHOO = {
    "REGULAR": "open",
    "PRE": "pre-market",
    "PREPRE": "pre-market",
    "POST": "after-hours",
    "POSTPOST": "after-hours",
    "CLOSED": "closed",
}


def resolve_status(clock, yahoo_state=None):
    """clock: markets.clock.Clock instance or sm.market-style module with market_status()."""
    base = clock.market_status()
    if not yahoo_state:
        return base
    ys = str(yahoo_state).strip().upper()
    mapped = _YAHOO.get(ys)
    if not mapped:
        return base
    if mapped == "open":
        return "open"
    if base == "open":
        return "open"
    return mapped


def yahoo_state_from(spark_bucket, yahoo_sym):
    if not spark_bucket or not yahoo_sym:
        return None
    g = spark_bucket.get(yahoo_sym)
    return (g or {}).get("market_state")