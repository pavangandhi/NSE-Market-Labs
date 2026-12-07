from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

PROFILES = {
    "in": {
        "id": "in",
        "label": "India (NSE)",
        "benchmark": "NIFTY 50",
        "benchmark_short": "NIFTY",
        "default_sym": "RELIANCE",
        "default_sector": "Energy",
        "tz": "Asia/Kolkata",
        "session": ((9, 15), (15, 30)),
        "data_dir": ROOT / "data",
        "yahoo_suffix": ".NS",
        "news_gl": ("en-IN", "IN", "IN:en"),
        "sm_indices": {"NIFTY": "^NSEI", "BANKNIFTY": "^NSEBANK", "SENSEX": "^BSESN"},
        "research_indices": {"NIFTY", "BANKNIFTY", "SENSEX", "FINNIFTY", "MIDCPNIFTY"},
        "yahoo_prepost": True,
    },
    "us": {
        "id": "us",
        "label": "United States",
        "benchmark": "S&P 500",
        "benchmark_short": "S&P",
        "default_sym": "AAPL",
        "default_sector": "Technology",
        "tz": "America/New_York",
        "session": ((9, 30), (16, 0)),
        # Extended cash session window (~23h): 04:00 ET → 03:00 ET next day (1h maintenance gap).
        "session_extended": {"open": (4, 0), "close": (3, 0), "overnight": True},
        "replay_minutes": 1380,
        "data_dir": ROOT / "data" / "us",
        "yahoo_suffix": "",
        "news_gl": ("en-US", "US", "US:en"),
        "sm_indices": {"SPX": "^GSPC", "NASDAQ": "^IXIC", "DOW": "^DJI"},
        "research_indices": {"SPX", "NASDAQ", "DOW"},
        "yahoo_prepost": True,
    },
}


def yahoo_symbol(prof, sym):
    if sym.startswith("^") or sym.endswith("=X") or sym.endswith("=F"):
        return sym
    s = sym.replace(".", "-")
    return s + prof["yahoo_suffix"]