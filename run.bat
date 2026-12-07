@echo off
rem Starts the dashboard at http://localhost:8810 and opens it in the browser.
cd /d "%~dp0"
set PYTHONUTF8=1
if not exist .venv\Scripts\python.exe (echo Run install.bat first. & pause & exit /b 1)
if exist alpaca_env.bat call alpaca_env.bat
rem Only one server should listen on 8810 — stale copies show yesterday's US close from Yahoo meta.
.venv\Scripts\python -c "import subprocess;re;o=subprocess.check_output('netstat -ano',text=True,errors='ignore');pids={ln.split()[-1] for ln in o.splitlines() if ':8810' in ln and 'LISTENING' in ln};[subprocess.run(['taskkill','/PID',p,'/F'],capture_output=True) for p in pids];print('cleared port 8810:',len(pids),'old listener(s)') if pids else 0"
start "" http://localhost:8810/index.html
.venv\Scripts\python -u app.py
