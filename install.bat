@echo off
rem One-time install: private Python env, libraries, then India + US data and swing backtests (20-45 min).
cd /d "%~dp0"
set PYTHONUTF8=1
where py >nul 2>nul && (set PY=py -3) || (set PY=python)
%PY% -c "import sys; assert sys.version_info >= (3, 10)" || (echo Python 3.10+ is needed: https://www.python.org/downloads/ & pause & exit /b 1)
%PY% -m venv .venv
.venv\Scripts\python -m pip install -q --upgrade pip
.venv\Scripts\pip install -q -r requirements.txt
if not exist data mkdir data
if not exist data\us mkdir data\us
echo.
echo Downloading and backtesting India (NSE) then United States (S&P 500). This takes 20-45 minutes.
echo Keep this window open.
echo.
.venv\Scripts\python -m lab.setup --all
echo.
echo Installed. Start any time with run.bat — use the Market dropdown for India or US.
pause