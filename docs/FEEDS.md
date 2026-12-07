# Market data feeds

## India (default)

| Layer | Source |
|--------|--------|
| Smart Money | `sm/feed.py` — Yahoo spark (1m) + NSE market-watch (F&O list, O/H/L/value) |
| Sector map | `sx/live.py` — NSE allIndices + market-watch; Yahoo spark for focused symbols |
| History / charts | Yahoo chart API, NSE CSV/archives where configured |
| Session clock | NSE hours (09:15–15:30 IST) in `sm/market.py` |

India is **not** wired to TradingView; keep NSE/Yahoo unless you add a separate provider.

## United States (default)

| Layer | Source |
|--------|--------|
| Smart Money | `us/feed.py` — pluggable provider (`markets/feeds/`) |
| Sector map | `us/live.py` — same provider for spark batches |
| Charts | Yahoo chart API (even when quotes come from TV UDF) |
| Extended session | Profile `session_extended`: 04:00 → 03:00 ET next day (~23h active window for status/polling) |

Default provider: **yahoo** (`markets/feeds/yahoo_us.py`). US uses `includePrePost=true` on chart/spark calls and picks `preMarketPrice` / `postMarketPrice` when Yahoo reports `PRE` / `POST` (delayed quotes; no extra config file needed).

## TradingView UDF binding

TradingView does **not** expose a single public REST key for the desktop app. What *is* supported is a **UDF-compatible HTTP server** (the same backend used by the [Charting Library datafeed](https://www.tradingview.com/charting-library-docs/latest/connecting_data/UDF/)).

If your broker/data vendor gives you a UDF endpoint (or you run one that bridges your TV subscription), point market-lab at it:

1. Copy `data/us/feed.json.example` → `data/us/feed.json`
2. Set `"us_feed": "tv_udf"` and `"tv_udf_url": "https://your-server"`  
   **or** environment variables:
   - `ML_US_FEED=tv_udf`
   - `ML_TV_UDF_URL=https://your-server`
3. Map symbols under `tv_symbols` (Yahoo-style keys → TV symbols, e.g. `NASDAQ:AAPL`, `TVC:SPX`).
4. Restart `python -u app.py` — boot log shows `US quotes: tv_udf`.

Required UDF routes (minimum):

- `GET /config`
- `GET /quotes?symbols=EXCHANGE:SYMBOL,...` returning `{ "s": "ok", "d": [ { "s": "ok", "n": "...", "v": { "lp": ..., "prev_close_price": ... } } ] }`

If `/quotes` fails or returns no minute history, the adapter **falls back to Yahoo** for missing symbols so the UI keeps working.

## What TradingView cannot do out of the box

- Plugging in your **TradingView.com login** directly into this Python app (no official API).
- Replacing **NSE** cash-market official stats without NSE or a licensed vendor.

## Env reference

| Variable | Meaning |
|----------|---------|
| `ML_US_FEED` | `yahoo` (default) or `tv_udf` |
| `ML_TV_UDF_URL` | Base URL of UDF server (no trailing slash) |