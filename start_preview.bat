@echo off
setlocal

cd /d "%~dp0"
set "PREVIEW_URL=http://127.0.0.1:8766/preview"

echo Starting clean preview server...
echo.
echo Preview URL:
echo %PREVIEW_URL%
echo.
echo Keep this window open while editing. Close it to stop the server.
echo.

start "" powershell -NoProfile -WindowStyle Hidden -Command "Start-Sleep -Milliseconds 800; Start-Process '%PREVIEW_URL%'"

where py >nul 2>nul
if %errorlevel%==0 (
  py -3 preview_server.py
) else (
  python preview_server.py
)

echo.
echo Preview server stopped.
pause
