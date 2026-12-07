from .alpaca_us import AlpacaUsProvider
from .config import load_us_feed_config
from .tv_udf import TvUdfProvider
from .yahoo_us import YahooUsProvider

_cached = {}


def us_feed_provider(prof, clock):
    key = prof["id"]
    if key in _cached:
        return _cached[key]
    cfg = load_us_feed_config(prof["data_dir"])
    kind = (cfg.get("us_feed") or "yahoo").lower()
    if kind in ("tv", "tv_udf", "tradingview", "udf"):
        url = cfg.get("tv_udf_url")
        if not url:
            raise RuntimeError("ML_US_FEED=tv_udf but no tv_udf_url in data/us/feed.json or ML_TV_UDF_URL")
        p = TvUdfProvider(prof, clock, url, cfg.get("tv_symbols"))
    elif kind in ("alpaca", "alpaca_paper", "alpaca-paper"):
        p = AlpacaUsProvider(
            prof,
            clock,
            key_id=cfg.get("alpaca_key_id"),
            secret_key=cfg.get("alpaca_secret_key"),
            data_base=cfg.get("alpaca_data_url") or "https://data.alpaca.markets",
            feed=cfg.get("alpaca_feed") or "iex",
            paper_base=cfg.get("alpaca_paper_url") or "https://paper-api.alpaca.markets",
        )
    else:
        p = YahooUsProvider(prof, clock)
    _cached[key] = p
    return p