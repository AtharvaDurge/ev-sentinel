@echo off
setlocal
cd /d "%~dp0"
docker compose up -d --wait || goto fail
docker compose exec -T db psql -U ev_owner -d ev -f /ev-import.sql || goto fail
start "" "http://localhost:3001/d/ev-sentinel"
exit /b 0
:fail
echo Start Docker Desktop and check the error above. See README.md.
pause
exit /b 1
