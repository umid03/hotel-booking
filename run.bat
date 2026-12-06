@echo off
setlocal
cd /d "%~dp0"

if /I "%~1"=="stop" goto stop

where docker >nul 2>nul
if errorlevel 1 (
    echo Docker was not found. Install Docker Desktop and make sure it is on PATH.
    exit /b 1
)

docker info >nul 2>nul
if errorlevel 1 (
    echo Docker Desktop is not running. Start it, then run this file again.
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    where python >nul 2>nul
    if errorlevel 1 (
        echo Python was not found. Install Python 3 and add it to PATH.
        exit /b 1
    )
    python -m venv .venv
    if errorlevel 1 exit /b 1
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 exit /b 1
)

docker compose up -d --wait
if errorlevel 1 exit /b 1

echo.
echo API is starting at http://127.0.0.1:5080
echo Press Ctrl+C to stop the API. Run "run.bat stop" to stop Docker services.
echo.
".venv\Scripts\python.exe" main.py
exit /b %errorlevel%

:stop
docker compose down
exit /b %errorlevel%
