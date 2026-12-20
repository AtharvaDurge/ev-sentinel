@echo off
cd /d "%~dp0app"
echo EV Sentinel offline replay
echo Open http://127.0.0.1:8765/index.html in your browser.
echo Keep this window open. Press Ctrl+C to stop.
python -m http.server 8765 --bind 127.0.0.1
if errorlevel 1 pause
