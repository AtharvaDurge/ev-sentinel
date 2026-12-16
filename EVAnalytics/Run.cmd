@echo off
setlocal
cd /d "%~dp0"
set "PY=python"
if exist "..\.venv\Scripts\python.exe" set "PY=..\.venv\Scripts\python.exe"
"%PY%" -c "import pandas,numpy,sklearn,joblib" >nul 2>&1
if errorlevel 1 (
  python -m venv ..\.venv || goto fail
  "..\.venv\Scripts\python.exe" -m pip install -r requirements.txt || goto fail
  set "PY=..\.venv\Scripts\python.exe"
)
"%PY%" -u run.py || goto fail
"%PY%" verify.py || goto fail
"%PY%" -u ResearchV2\run_research.py || goto fail
start "" "build\dashboard.html"
exit /b 0
:fail
echo Pipeline failed. Read the error above. Check README.md.
pause
exit /b 1
