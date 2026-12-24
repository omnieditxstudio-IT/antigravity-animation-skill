@echo off
setlocal EnableExtensions EnableDelayedExpansion
cd /d "%~dp0"
title Omni Animate Studio - Environment Setup

echo.
echo ============================================================================
echo   Omni Animate Studio - Smart Environment Setup ^& Dependency Installer
echo ============================================================================
echo   Detects what is already installed, downloads only what is missing,
echo   and verifies the pipeline on this Windows machine.
echo.

set "MISSING_WINGET=0"
where winget >nul 2>nul
if errorlevel 1 set "MISSING_WINGET=1"

:: ----------------------------------------------------------------------------
:: 1. Node.js 20+
:: ----------------------------------------------------------------------------
echo [1/6] Checking Node.js 20+...
set "NEED_NODE=0"
where node >nul 2>nul
if errorlevel 1 (
    set "NEED_NODE=1"
) else (
    for /f "tokens=1 delims=." %%v in ('node -v 2^>nul') do (
        set "NODE_RAW=%%v"
        set "NODE_MAJ=!NODE_RAW:v=!"
        if !NODE_MAJ! LSS 20 set "NEED_NODE=1"
    )
)
if "!NEED_NODE!"=="1" (
    echo   [MISSING] Node.js 20+ not found.
    if "!MISSING_WINGET!"=="1" (
        echo   [ERROR] winget unavailable. Install Node.js LTS from https://nodejs.org/
    ) else (
        echo   [INSTALL] Downloading Node.js LTS via winget...
        winget install --id OpenJS.NodeJS.LTS -e --accept-package-agreements --accept-source-agreements
        call :refresh_path
    )
) else (
    for /f "delims=" %%v in ('node -v') do echo   [OK] Node.js %%v already installed.
)

:: ----------------------------------------------------------------------------
:: 2. Python 3.10+
:: ----------------------------------------------------------------------------
echo [2/6] Checking Python 3.10+...
set "NEED_PY=0"
python -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul
if errorlevel 1 set "NEED_PY=1"
if "!NEED_PY!"=="1" (
    echo   [MISSING] Python 3.10+ not found.
    if "!MISSING_WINGET!"=="1" (
        echo   [ERROR] winget unavailable. Install Python 3.12+ from https://www.python.org/downloads/
        pause
        exit /b 1
    ) else (
        echo   [INSTALL] Downloading Python 3.12 via winget...
        winget install --id Python.Python.3.12 -e --accept-package-agreements --accept-source-agreements
        call :refresh_path
        python -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul
        if errorlevel 1 (
            echo   [ERROR] Python installed but PATH not active yet. Close and re-run requirement.bat.
            pause
            exit /b 1
        )
    )
) else (
    for /f "delims=" %%v in ('python -c "import sys; print(sys.version.split()[0])"') do echo   [OK] Python %%v already installed.
)

:: ----------------------------------------------------------------------------
:: 3. FFmpeg & FFprobe
:: ----------------------------------------------------------------------------
echo [3/6] Checking FFmpeg ^& FFprobe...
set "NEED_FFMPEG=0"
where ffmpeg >nul 2>nul
if errorlevel 1 set "NEED_FFMPEG=1"
where ffprobe >nul 2>nul
if errorlevel 1 set "NEED_FFMPEG=1"
if "!NEED_FFMPEG!"=="1" (
    echo   [MISSING] FFmpeg / FFprobe not found on PATH.
    if "!MISSING_WINGET!"=="1" (
        echo   [ERROR] winget unavailable. Install FFmpeg from https://www.gyan.dev/ffmpeg/builds/
    ) else (
        echo   [INSTALL] Downloading FFmpeg via winget...
        winget install --id Gyan.FFmpeg -e --accept-package-agreements --accept-source-agreements
        call :refresh_path
    )
) else (
    echo   [OK] FFmpeg and FFprobe already installed.
)

:: ----------------------------------------------------------------------------
:: 4. Python Packages (check each one individually; install only missing)
:: ----------------------------------------------------------------------------
echo [4/6] Checking required Python packages...
for /f "usebackq delims=" %%m in (`python -c "import importlib.util as u; pkgs=[('numpy','numpy'),('PIL','pillow'),('requests','requests'),('playwright','playwright'),('faster_whisper','faster-whisper'),('torch','torch'),('pocket_tts','pocket-tts'),('yt_dlp','yt-dlp')]; print(' '.join(pip for mod,pip in pkgs if u.find_spec(mod) is None))"`) do set "MISSING_PIPS=%%m"
if defined MISSING_PIPS (
    echo   [MISSING] Installing only missing Python packages: !MISSING_PIPS!
    python -m pip install --upgrade pip
    python -m pip install !MISSING_PIPS!
    if errorlevel 1 (
        echo   [WARN] pip install returned non-zero status. Check output above.
    )
) else (
    echo   [OK] All Python packages already installed ^(numpy, pillow, requests, playwright, faster-whisper, torch, pocket-tts, yt-dlp^).
)

:: ----------------------------------------------------------------------------
:: 5. Playwright Chromium Browser
:: ----------------------------------------------------------------------------
echo [5/6] Checking Playwright Chromium browser...
python -c "import os, sys; from playwright.sync_api import sync_playwright; p=sync_playwright().start(); ex=p.chromium.executable_path; p.stop(); sys.exit(0 if os.path.exists(ex) else 1)" >nul 2>nul
if errorlevel 1 (
    echo   [MISSING] Downloading Playwright Chromium browser...
    python -m playwright install chromium
) else (
    echo   [OK] Playwright Chromium browser already installed.
)

:: ----------------------------------------------------------------------------
:: 6. AI Director CLI Detection & Final Self-Test
:: ----------------------------------------------------------------------------
echo [6/6] Checking supported AI Director CLIs ^(agy / claude / codex / opencode^)...
set "FOUND_AGENT=0"
for %%a in (agy claude codex opencode) do (
    where %%a >nul 2>nul
    if not errorlevel 1 (
        echo   [OK] Found agent CLI: %%a
        set "FOUND_AGENT=1"
    ) else (
        echo   [--] Optional CLI not found: %%a
    )
)
if "!FOUND_AGENT!"=="0" (
    echo.
    echo   [NOTICE] No supported AI CLI ^(agy, claude, or codex^) was detected on PATH.
    echo            Web Studio needs at least one installed to plan scenes autonomously.
    where npm >nul 2>nul
    if not errorlevel 1 (
        choice /M "Install [C] Claude Code, [X] OpenAI Codex CLI, or [N] Skip" /C NCX /N /T 15 /D N
        if errorlevel 3 (
            npm install -g @openai/codex
        ) else if errorlevel 2 (
            npm install -g @anthropic-ai/claude-code
        )
    )
)

echo.
echo [Verify] Running pipeline self-tests...
python -m unittest discover -s tests -q
if errorlevel 1 (
    echo   [WARN] Some verification tests failed. Review details above.
) else (
    echo   [OK] All pipeline unit tests passed.
)

echo.
echo ============================================================================
echo   Setup check finished.
echo   Launch Web Studio UI:
echo     python skills\kinetic-story-director\scripts\studio_server.py
echo ============================================================================
echo.
choice /M "Launch Omni Animate Studio Web UI now [Y/N]" /C YN /N
if errorlevel 2 goto :done
python skills\kinetic-story-director\scripts\studio_server.py

:done
pause
exit /b 0

:refresh_path
for /f "usebackq delims=" %%p in (`powershell -NoProfile -Command "$m=[Environment]::GetEnvironmentVariable('Path','Machine'); $u=[Environment]::GetEnvironmentVariable('Path','User'); Write-Output ($m+';'+$u)"`) do set "PATH=%%p;%PATH%"
goto :eof
