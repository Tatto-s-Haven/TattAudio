@echo off
title TattAudio Backend Server
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment not found. Run setup.ps1 first.
    pause
    exit /b 1
)

echo ==================================================
echo   TattAudio Hybrid TTS Backend Starting...
echo   Local URL:  http://127.0.0.1:8000
echo   GitHub Pages can connect to http://127.0.0.1:8000
echo   For remote HTTPS access, run in another window:
echo     cloudflared tunnel --url http://127.0.0.1:8000
echo ==================================================
echo.

".venv\Scripts\python.exe" -m uvicorn app.server:app --host 0.0.0.0 --port 8000
pause
