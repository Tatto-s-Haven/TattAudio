@echo off
title TattAudio Public Backend Launcher
cd /d "%~dp0"

if /I "%~1"=="local" (
    ".venv\Scripts\python.exe" -m uvicorn app.server:app --host 0.0.0.0 --port 8000
    pause
    exit /b 0
)

powershell -ExecutionPolicy Bypass -File "%~dp0Start-TattAudio-Public.ps1"
pause
