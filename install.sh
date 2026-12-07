#!/bin/bash
# One-time install: private Python environment, then India + US data and swing backtests (20-45 minutes).
set -e
cd "$(dirname "$0")"
PY=$(command -v python3 || true)
if [ -z "$PY" ]; then echo "Python 3.10+ is needed: https://www.python.org/downloads/"; exit 1; fi
"$PY" -c 'import sys; assert sys.version_info >= (3, 10), "Python 3.10 or newer is needed"'
if [ ! -x .venv/bin/python ]; then
  "$PY" -m venv .venv
fi
.venv/bin/pip install -q --upgrade pip
.venv/bin/pip install -q -r requirements.txt
mkdir -p data data/us
echo "Seeding US config into data/us ..."
.venv/bin/python -m lab.seed_config
echo
echo "Downloading and backtesting India (NSE) then United States (S&P 500). This takes 20-45 minutes."
.venv/bin/python -m lab.setup --all --force
echo
echo "Done. Start with:  ./run.sh"
echo "Optional US live: cp alpaca_env.sh.example alpaca_env.sh  (see SETUP.md)"