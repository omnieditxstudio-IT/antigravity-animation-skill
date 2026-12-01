@echo off
setlocal
cd /d "%~dp0"
title Kinetic Story Studio

python -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python 3.10+ not found on PATH. Run requirement.bat first.
    pause
    exit /b 1
)

if not "%~1"=="" goto :launch

python -c "import urllib.request; r=urllib.request.urlopen('http://127.0.0.1:8765/api/settings', timeout=0.3); raise SystemExit(0 if r.status==200 and b'elevenlabs_configured' in r.read() else 1)" >nul 2>nul
if not errorlevel 1 (
    echo [web_studio] Kinetic Story Studio is already running at: http://127.0.0.1:8765/
    start "" "http://127.0.0.1:8765/"
    exit /b 0
)

:launch
python skills\kinetic-story-director\scripts\studio_server.py %*
if errorlevel 1 (
    echo.
    echo [ERROR] Web Studio exited with an error. Run requirement.bat if dependencies are missing.
    pause
    exit /b 1
)
