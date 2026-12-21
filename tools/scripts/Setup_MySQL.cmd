@echo off
cd /d "%~dp0..\.."
echo EV Sentinel - optional MySQL database setup
python -m pip install -r analytics\database\requirements.txt
if errorlevel 1 goto :failed
python analytics\database\manage.py sync %*
if errorlevel 1 goto :failed
echo SQL import, verification and offline export completed.
pause
exit /b 0
:failed
echo Setup failed. Check the message above and docs\database.md.
pause
exit /b 1
