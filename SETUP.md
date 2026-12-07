# New machine setup

Use this when you copy the project to another PC or clone from git.

## What to copy

| Copy | Skip (rebuilt by install) |
|------|---------------------------|
| All source code (`app.py`, `lab/`, `web/`, `install.bat`, …) | `.venv/` |
| `config/` templates | `data/` (history, caches, research) |
| `alpaca_env.bat.example` | `alpaca_env.bat` (secrets — recreate locally) |
| Optional: zip of `data/` if you want to **move** existing backtests | `__pycache__/` |

**Do not commit or share** `alpaca_env.bat` — it holds API keys.

## Windows (fresh machine)

1. Install **Python 3.10+** from [python.org](https://www.python.org/downloads/) and tick **Add python.exe to PATH**.
2. Open the project folder.
3. Double-click **`install.bat`** once (20–45 minutes: India + US data and swing backtests).
4. Double-click **`run.bat`** → **http://localhost:8810/** → **Market** menu for India or US.

## Mac / Linux

```bash
cd path/to/market-lab
bash install.sh
bash run.sh
```

## Optional: US live quotes (Alpaca)

Default US quotes use **Yahoo** (no keys).

For **Alpaca** (paper or live keys):

1. Copy `alpaca_env.bat.example` → `alpaca_env.bat` (Windows) or `alpaca_env.sh.example` → `alpaca_env.sh` (Mac/Linux).
2. Paste your **Key ID** and **Secret** from [Alpaca](https://app.alpaca.markets/).
3. Copy `config/us/feed.alpaca.json` → `data/us/feed.json` (overwrites feed only if you want Alpaca).
4. Start with `run.bat` / `run.sh` (they load the env file automatically if present).

Details: [docs/FEEDS.md](docs/FEEDS.md)

## After install

| Task | Command |
|------|---------|
| Daily use | `run.bat` or `bash run.sh` |
| Refresh all backtest data | `.venv\Scripts\python -m lab.setup --all` (Mac: `.venv/bin/python …`) |
| Check Alpaca keys | `call alpaca_env.bat` then `.venv\Scripts\python scripts\check_alpaca.py` |

## Troubleshooting

- **Port 8810 / stale prices:** `run.bat` clears old listeners; close extra terminals running `app.py`.
- **US search (ARM, TSM, …):** Sector map search includes S&P 500 + watchlist + Yahoo lookup; edit `config/us/watchlist.json` then copy into `data/us/watchlist.json` or re-run `python -m lab.seed_config` on a machine that has no `data/us/watchlist.json` yet.
- **Python not found:** reinstall Python with PATH enabled, or use `py -3` on Windows.