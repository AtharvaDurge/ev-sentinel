@echo off
cd /d "%~dp0"
echo Building the OpenStreetMap basemap. Internet is required for this one-time step.
python -m pip install requests "shapely>=2.0"
if errorlevel 1 goto :failed
python build\make_basemap.py
if errorlevel 1 goto :failed
echo Basemap successfully generated. Open index.html again.
pause
exit /b 0
:failed
echo Basemap not generated. The schematic fallback still works.
echo Wait and retry or see the README for smaller tiles and endpoint options.
pause
exit /b 1
