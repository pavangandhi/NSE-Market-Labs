@echo off
rem One-time install: private Python env, libraries, then India + US data and swing backtests (20-45 min).
cd /d "%~dp0"
set PYTHONUTF8=1
where py >nul 2>nul && (set PY=py -3) || (set PY=python)
%PY% -c "import sys; assert sys.version_info >= (3, 10)" || (echo Python 3.10+ is needed: https://www.python.org/downloads/ & pause & exit /b 1)
if not exist .venv\Scripts\python.exe (
  %PY% -m venv .venv
)
.venv\Scripts\python -m pip install -q --upgrade pip
.venv\Scripts\pip install -q -r requirements.txt
if not exist data mkdir data
if not exist data\us mkdir data\us
echo Seeding US config templates into data\us ...
.venv\Scripts\python -m lab.seed_config
echo(
echo Downloading India ^(NSE^) and US ^(S^&P 500^). First run usually takes 20-45 minutes.
echo Keep this window open.
echo(
.venv\Scripts\python -m lab.setup --all --force
echo(
echo(
echo Done.
echo   - Daily: double-click run.bat  ^(http://localhost:8810/^)
echo   - Optional US live: alpaca_env.bat.example -^> alpaca_env.bat + config\us\feed.alpaca.json -^> data\us\feed.json
echo   - See SETUP.md for a new PC checklist.
pause