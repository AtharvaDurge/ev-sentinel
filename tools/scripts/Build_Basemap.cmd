@echo off
cd /d "%~dp0..\.."
echo Optional EV Sentinel map generation. Internet is required.
python -m pip install requests "shapely>=2.0" pillow numpy rasterio
if errorlevel 1 goto :failed
python tools\build\make_basemap.py %*
if errorlevel 1 goto :failed
echo Basemap generated. Open index.html again.
pause
exit /b 0
:failed
echo Map build did not complete. See docs\map.md for recovery instructions.
pause
exit /b 1
