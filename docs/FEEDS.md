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

## Alpaca (paper or live keys)

Alpaca splits **trading** and **market data**:

| API | Base URL | Used for |
|-----|----------|----------|
| Paper trading | `https://paper-api.alpaca.markets/v2` | Account/orders only (optional health check on boot) |
| Market data | `https://data.alpaca.markets/v2` | **Live US stock quotes** (snapshots + 1m bars) |

Use your **paper** key pair from [Alpaca](https://app.alpaca.markets/) — the same keys work against `data.alpaca.markets`. Do **not** put secrets in git; set environment variables or a local `alpaca_env.bat` (see `alpaca_env.bat.example`).

1. Copy `data/us/feed.json.example` → `data/us/feed.json` (repo includes a starter with `"us_feed": "alpaca"`).
2. Set keys (PowerShell example):

```powershell
$env:APCA_API_KEY_ID = "PK..."
$env:APCA_API_SECRET_KEY = "..."
```

3. Restart `run.bat` — boot log should show `US quotes: alpaca` and optionally `Alpaca paper trading API OK`.
4. Check `GET /api/feed/info?market=us` for `provider`, `alpaca_feed` (`iex` on free tier; `sip` if your subscription includes it).

Index symbols (`^GSPC`, `^IXIC`, `^DJI`) still use **Yahoo** (Alpaca stocks API has no index ticks). Charts remain Yahoo unless you add another source later.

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
| `ML_US_FEED` | `yahoo` (default), `alpaca`, or `tv_udf` |
| `APCA_API_KEY_ID` | Alpaca paper or live API key ID |
| `APCA_API_SECRET_KEY` | Alpaca secret key |
| `ML_ALPACA_DATA_URL` | Default `https://data.alpaca.markets` |
| `ML_ALPACA_PAPER_URL` | Default `https://paper-api.alpaca.markets` (trading API check only) |
| `ML_ALPACA_FEED` | `iex` (default), `sip`, `delayed_sip`, etc. |
| `ML_TV_UDF_URL` | Base URL of UDF server (no trailing slash) |