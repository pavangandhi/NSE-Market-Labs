#!/bin/bash
# Starts the dashboard at http://localhost:8810 (and opens it). If it is already running, just opens it.
cd "$(dirname "$0")"
export PYTHONUTF8=1
[ -f ./alpaca_env.sh ] && . ./alpaca_env.sh
URL=http://localhost:8810/index.html
pids=$(lsof -ti :8810 2>/dev/null || true)
[ -n "$pids" ] && kill $pids 2>/dev/null || true
opener=$(command -v open || command -v xdg-open || echo true)
if curl -s -m 2 -o /dev/null "http://localhost:8810/api/status"; then echo "Already running: http://localhost:8810"; "$opener" "$URL"; exit 0; fi
[ -x .venv/bin/python ] || { echo "Run ./install.sh first."; exit 1; }
( sleep 4; "$opener" "$URL" ) >/dev/null 2>&1 &
exec .venv/bin/python -u app.py
