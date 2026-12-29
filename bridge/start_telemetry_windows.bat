@echo off
setlocal
title AI Agents 3D Office - Telemetry Bridge

rem Move to repo root regardless of where this script is double-clicked from
pushd "%~dp0.."

where python >nul 2>&1
if %errorlevel%==0 (
  set "PY=python"
) else (
  where py >nul 2>&1
  if %errorlevel%==0 (
    set "PY=py -3"
  ) else (
    echo [ERROR] Python 3 not found on PATH. Install Python 3.10+ from https://python.org
    pause
    exit /b 1
  )
)

echo.
echo ========================================================
echo   AI Agents 3D Office - Live Telemetry Bridge
echo   Web Viewer : http://127.0.0.1:8765/
echo   API Status : http://127.0.0.1:8765/api/status
echo   Press Ctrl+C to stop.
echo ========================================================
echo.

%PY% bridge\telemetry_server.py --port 8765 --simulate %*
if errorlevel 1 (
  echo.
  echo [INFO] Telemetry server exited with error %errorlevel%.
  pause
)
popd
endlocal
